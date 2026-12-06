"""Process validation, explainable rules and deterministic scenario calculations."""
from __future__ import annotations

import copy
import json
import math
from decimal import Decimal
from pathlib import Path

TECHNOLOGIES = ("Вручную", "Правила", "API", "OCR + проверка", "LLM + проверка", "ML + проверка", "RPA")
POLICIES = {"allow", "human_review", "manual_only"}
MAX_FILE_BYTES = 5 * 1024 * 1024


class ValidationError(ValueError):
    def __init__(self, message, field=None):
        super().__init__(message)
        self.field = field


def number(value, field, minimum=0, maximum=1_000_000_000):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"{field}: нужно число.")
    if not minimum <= value <= maximum or not math.isfinite(value):
        raise ValidationError(f"{field}: допустимо число от {minimum} до {maximum}.")
    return value


def text(value, field):
    if not isinstance(value, str) or not value.strip() or len(value) > 500:
        raise ValidationError(f"{field}: нужна непустая строка длиной до 500 символов.")
    return value


def validate_process(data):
    if not isinstance(data, dict):
        raise ValidationError("Процесс должен быть JSON-объектом.")
    for key in ("process_id", "name", "monthly_volume", "hourly_cost_rub", "steps"):
        if key not in data:
            raise ValidationError(f"Нет обязательного поля: {key}.")
    text(data["process_id"], "process_id")
    text(data["name"], "name")
    number(data["monthly_volume"], "monthly_volume")
    number(data["hourly_cost_rub"], "hourly_cost_rub")
    steps = data["steps"]
    if not isinstance(steps, list) or not 1 <= len(steps) <= 30:
        raise ValidationError("steps: нужен список из 1–30 этапов.")
    ids = set()
    for i, step in enumerate(steps):
        prefix = f"Этап {i + 1}"
        if not isinstance(step, dict):
            raise ValidationError(f"{prefix}: нужен объект.")
        for key in ("step_id", "name", "role", "action_type", "processing_min", "waiting_min", "automation_policy", "next_steps"):
            if key not in step:
                raise ValidationError(f"{prefix}: нет поля {key}.")
        for key in ("step_id", "name", "role", "action_type"):
            text(step[key], f"{prefix}, {key}")
        if step["step_id"] in ids:
            raise ValidationError(f"Повторяется step_id: {step['step_id']}.")
        ids.add(step["step_id"])
        number(step["processing_min"], f"{prefix}, processing_min", maximum=1_000_000)
        number(step["waiting_min"], f"{prefix}, waiting_min", maximum=1_000_000)
        if "error_rate" in step:
            number(step["error_rate"], f"{prefix}, error_rate", maximum=1)
        if not isinstance(step["automation_policy"], str) or step["automation_policy"] not in POLICIES:
            raise ValidationError(f"{prefix}: automation_policy должен быть allow, human_review или manual_only.")
        links = step["next_steps"]
        if not isinstance(links, list) or any(not isinstance(x, str) for x in links):
            raise ValidationError(f"{prefix}: next_steps должен быть списком строк step_id.")
        if len(links) != len(set(links)):
            raise ValidationError(f"{prefix}: повторяются связи.")
    for step in steps:
        for target in step["next_steps"]:
            if target not in ids:
                raise ValidationError(f"Этап {step['step_id']}: связь с неизвестным этапом {target}.")
    topological_layers(data)  # Reject cycles instead of drawing a misleading process.
    return copy.deepcopy(data)


def topological_layers(process):
    steps = process["steps"]
    indegree = {s["step_id"]: 0 for s in steps}
    by_id = {s["step_id"]: s for s in steps}
    for step in steps:
        for target in step["next_steps"]:
            indegree[target] += 1
    layers, seen = [], 0
    current = [key for key, degree in indegree.items() if degree == 0]
    while current:
        layers.append(current)
        seen += len(current)
        following = []
        for key in current:
            for target in by_id[key]["next_steps"]:
                indegree[target] -= 1
                if indegree[target] == 0:
                    following.append(target)
        current = following
    if seen != len(steps):
        raise ValidationError("Граф содержит цикл. Эта версия поддерживает процессы без циклов.")
    return layers


def is_linear(process):
    layers = topological_layers(process)
    return len(layers) == len(process["steps"]) and all(len(s["next_steps"]) <= 1 for s in process["steps"])


def _decimal(value):
    return Decimal(str(value))


def metrics(process, volume=None, rate=None):
    volume = process["monthly_volume"] if volume is None else volume
    rate = process["hourly_cost_rub"] if rate is None else rate
    number(volume, "Объём")
    number(rate, "Ставка")
    active = sum((_decimal(s["processing_min"]) for s in process["steps"]), Decimal(0))
    waiting = sum((_decimal(s["waiting_min"]) for s in process["steps"]), Decimal(0))
    hours = _decimal(volume) * active / 60
    return {"active": active, "waiting": waiting, "cycle": active + waiting,
            "hours": hours, "cost": _decimal(volume) * active * _decimal(rate) / 60}


def new_scenario(process):
    original = validate_process(process)
    return {"format": "ai-process-architect-scenario-v1", "as_is": original,
            "to_be": copy.deepcopy(original), "volume": original["monthly_volume"],
            "rate": original["hourly_cost_rub"], "edits": {}}


def validate_scenario(data):
    if not isinstance(data, dict) or data.get("format") != "ai-process-architect-scenario-v1":
        raise ValidationError("Неизвестный формат сценария.")
    original = validate_process(data.get("as_is"))
    modified = validate_process(data.get("to_be"))
    number(data.get("volume"), "Объём")
    number(data.get("rate"), "Ставка")
    if {k: v for k, v in original.items() if k != "steps"} != {k: v for k, v in modified.items() if k != "steps"}:
        raise ValidationError("Сценарий не должен менять свойства исходного процесса.")
    if len(original["steps"]) != len(modified["steps"]):
        raise ValidationError("В To-Be нельзя менять число этапов.")
    edits = data.get("edits")
    if not isinstance(edits, dict) or set(edits) - {s["step_id"] for s in original["steps"]}:
        raise ValidationError("Некорректный список допущений сценария.")
    for old, new in zip(original["steps"], modified["steps"]):
        if {k: v for k, v in old.items() if k not in ("processing_min", "waiting_min")} != {k: v for k, v in new.items() if k not in ("processing_min", "waiting_min")}:
            raise ValidationError("В To-Be нельзя менять структуру, роли и политики этапов.")
        edit = edits.get(old["step_id"])
        if edit is None:
            if old != new:
                raise ValidationError("Изменение времени требует явного допущения.")
        else:
            if not isinstance(edit, dict):
                raise ValidationError("Допущение должно быть объектом.")
            validate_edit(old, new["processing_min"], new["waiting_min"], edit.get("technology"),
                          edit.get("review_min"), edit.get("review_method"), edit.get("reason"))
    return copy.deepcopy(data)


def validate_edit(step, active, waiting, technology, review_min, review_method, reason):
    number(active, "Активное время", maximum=1_000_000)
    number(waiting, "Ожидание", maximum=1_000_000)
    number(review_min, "Время проверки", maximum=1_000_000)
    if technology not in TECHNOLOGIES:
        raise ValidationError("Выберите технологию из списка.")
    try:
        text(reason, "Обоснование / допущение")
    except ValidationError as exc:
        raise ValidationError(str(exc), "reason") from exc
    if not isinstance(review_method, str) or len(review_method) > 500:
        raise ValidationError("Описание ручного контроля должно быть строкой до 500 символов.", "review_method")
    if step["automation_policy"] == "manual_only":
        if technology != "Вручную" or active != step["processing_min"]:
            raise ValidationError("manual_only: этап остаётся ручным, активное время сохраняется.", "technology" if technology != "Вручную" else "active")
    if step["automation_policy"] == "human_review" and technology != "Вручную":
        if review_min <= 0 or active < review_min or not review_method.strip():
            field = "review" if review_min <= 0 else "active" if active < review_min else "review_method"
            message = {"review": "Укажите время проверки больше 0 мин.", "active": "Работа должна включать время проверки.", "review_method": "Опишите механизм проверки человеком."}[field]
            raise ValidationError(message, field)
    if "проверка" in technology and (review_min <= 0 or active < review_min or not review_method.strip()):
        field = "review" if review_min <= 0 else "active" if active < review_min else "review_method"
        message = {"review": "Укажите время проверки больше 0 мин.", "active": "Работа должна включать время проверки.", "review_method": "Опишите механизм проверки человеком."}[field]
        raise ValidationError(message, field)


def edit_step(scenario, step_id, active, waiting, technology, review_min, review_method, reason):
    original = next(s for s in scenario["as_is"]["steps"] if s["step_id"] == step_id)
    validate_edit(original, active, waiting, technology, review_min, review_method, reason)
    step = next(s for s in scenario["to_be"]["steps"] if s["step_id"] == step_id)
    step.update(processing_min=active, waiting_min=waiting)
    scenario["edits"][step_id] = {"technology": technology, "review_min": review_min,
                                   "review_method": review_method.strip(), "reason": reason.strip()}


def recommendations(process):
    """Rules classify evidence in the input; all reductions are editable hypotheses."""
    results = []
    for step in process["steps"]:
        active, waiting = step["processing_min"], step["waiting_min"]
        words = (step["action_type"] + " " + step["name"]).lower()
        policy = step["automation_policy"]
        technology, factor, problem = "Вручную", 1, "Явных оснований для автоматизации не найдено."
        if policy == "manual_only":
            problem = "Политика manual_only запрещает автоматизацию этапа."
        elif active >= 5:
            if any(w in words for w in ("уведом", "notify", "notification", "регистра", "registration", "transfer", "перенос", "integration")):
                technology, factor, problem = "API", 0.5, "Повторяемая регистрация, передача данных или уведомление."
            elif any(w in words for w in ("документ", "document", "text", "текст", "extract")):
                technology, factor, problem = "OCR + проверка", 0.65, "Извлечение данных из документов может требовать ручного труда."
            elif any(w in words for w in ("провер", "check", "validation", "validate")) and policy == "allow":
                technology, factor, problem = "Правила", 0.65, "Проверка может содержать повторяемые формальные условия."
        review = min(active, max(1, round(active * 0.2, 2))) if technology != "Вручную" and (policy == "human_review" or "проверка" in technology) else 0
        proposed = max(review, round(active * factor, 2))
        notes = []
        if waiting >= 30 and waiting > active:
            notes.append(f"Ожидание {waiting:g} мин превышает активную работу. Исследуйте очередь и доступность исполнителя; снижение ожидания не предлагается автоматически.")
        if step.get("error_rate", 0) >= 0.05:
            notes.append("Доля ошибок ≥ 5%: стоит проверить причины; её влияние не включено в денежный эффект.")
        results.append({"step_id": step["step_id"], "technology": technology,
                        "active": proposed, "waiting": waiting, "review_min": review,
                        "review_method": "Сотрудник сверяет результат с исходными данными и подтверждает его." if review else "",
                        "problem": problem, "evidence": f"Тип: {step['action_type']}; работа: {active:g} мин; ожидание: {waiting:g} мин; политика: {policy}.",
                        "reason": f"Гипотеза: {technology}, коэффициент активного времени {factor:g}. Нужна проверка на реальных замерах.",
                        "risk": "Проверьте наличие API, формальных правил или качество распознавания. Название этапа не доказывает техническую возможность автоматизации. Снижение времени — допущение.",
                        "notes": notes, "change": technology != "Вручную" and proposed < active})
    return results


def read_json(path):
    path = Path(path)
    if path.stat().st_size > MAX_FILE_BYTES:
        raise ValidationError("Файл слишком большой. Максимум — 5 МБ.")
    def reject_constant(value):
        raise ValidationError(f"Недопустимое число JSON: {value}.")
    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValidationError(f"Повторяется поле JSON: {key}.")
            result[key] = value
        return result
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"), parse_constant=reject_constant, object_pairs_hook=unique_keys)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValidationError(f"Не удалось прочитать JSON в UTF-8: {exc}") from exc


def load_scenario(path):
    data = read_json(path)
    if isinstance(data, dict) and "format" in data:
        return validate_scenario(data)
    return new_scenario(data)


def save_scenario(path, scenario):
    import os
    import tempfile
    validate_scenario(scenario)
    path = Path(path)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False, suffix=".tmp") as stream:
            temp = Path(stream.name)
            json.dump(scenario, stream, ensure_ascii=False, indent=2, allow_nan=False)
        os.replace(temp, path)
    finally:
        if temp is not None and temp.exists():
            temp.unlink()


def demo_process():
    names = ["Регистрация заявки", "Проверка документов", "Проверка данных", "Оценка рисков", "Согласование решения", "Уведомление заявителя"]
    roles = ["Оператор", "Специалист", "Аналитик", "Риск-менеджер", "Руководитель", "Оператор"]
    types = ["registration", "document_check", "validation", "risk_assessment", "approval", "notification"]
    active, waiting = [8, 18, 12, 15, 10, 5], [12, 40, 8, 60, 120, 5]
    policies = ["allow", "human_review", "allow", "manual_only", "manual_only", "allow"]
    return {"process_id": "P001", "name": "Обработка корпоративной заявки", "monthly_volume": 1000, "hourly_cost_rub": 1200,
            "steps": [{"step_id": f"S{i+1}", "name": name, "role": roles[i], "action_type": types[i],
                       "processing_min": active[i], "waiting_min": waiting[i], "automation_policy": policies[i],
                       "next_steps": [f"S{i+2}"] if i < 5 else []} for i, name in enumerate(names)]}
