import json
from pathlib import Path
from typing import Union

import networkx as nx
from jsonschema import Draft202012Validator
from pydantic import ValidationError

from architect.models import Assumptions, KPIResult, Policy, Process, Technology

DATA = Path(__file__).resolve().parent.parent / "data" / "official"


def read_json(raw: Union[str, bytes]):
    def reject_constant(value):
        raise ValueError(f"Недопустимое число JSON: {value}")

    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Повторяющийся ключ JSON: {key}")
            result[key] = value
        return result

    try:
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8-sig")
        return json.loads(raw, parse_constant=reject_constant, object_pairs_hook=unique_keys)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(f"Некорректный JSON/UTF-8: {exc}") from exc


def validate_schema(payload, filename):
    schema = json.loads((DATA / filename).read_text(encoding="utf-8-sig"))
    errors = list(Draft202012Validator(schema).iter_errors(payload))
    if errors:
        raise ValueError("Ошибка JSON Schema: " + "; ".join(
            f"{'.'.join(map(str, e.absolute_path)) or 'root'}: {e.message}" for e in errors[:10]))


def load_process(raw: Union[str, bytes]) -> Process:
    payload = read_json(raw)
    validate_schema(payload, "process.schema.json")
    try:
        return Process.model_validate(payload)
    except ValidationError as exc:
        raise ValueError(f"Ошибка модели: {exc}") from exc


def load_scenario(raw: Union[str, bytes], process: Process) -> Assumptions:
    payload = read_json(raw)
    validate_schema(payload, "to_be.schema.json")
    try:
        scenario = Assumptions.model_validate(payload)
        apply_assumptions(process, scenario)
        return scenario
    except ValidationError as exc:
        raise ValueError(f"Ошибка сценария: {exc}") from exc


def graph(process: Process) -> nx.DiGraph:
    result = nx.DiGraph()
    result.add_nodes_from(s.step_id for s in process.steps)
    result.add_edges_from((s.step_id, n) for s in process.steps for n in s.next_steps)
    return result


def calculate_kpi(process: Process) -> KPIResult:
    active = sum(s.processing_min for s in process.steps)
    waiting = sum(s.waiting_min for s in process.steps)
    hours = process.monthly_volume * active / 60
    return KPIResult(active_minutes=active, waiting_minutes=waiting, cycle_minutes=active + waiting,
                     labor_hours=hours, labor_cost_rub=hours * process.hourly_cost_rub,
                     calculation_basis="Линейный процесс, каждый этап один раз; учебная стоимость всех активных минут")


def empty_scenario(process: Process) -> Assumptions:
    return Assumptions(scenario_id="user-scenario", process_id=process.process_id, name="Пользовательский To-Be")


def apply_assumptions(process: Process, assumptions: Assumptions) -> Process:
    if assumptions.process_id != process.process_id:
        raise ValueError("process_id сценария не совпадает с As-Is")
    ids = [s.step_id for s in assumptions.step_overrides]
    if len(set(ids)) != len(ids):
        raise ValueError("Повторяющийся step_id в step_overrides")
    unknown = set(ids) - {s.step_id for s in process.steps}
    if unknown:
        raise ValueError(f"Неизвестные этапы допущений: {sorted(unknown)}")
    changes = {s.step_id: s for s in assumptions.step_overrides}
    payload = process.model_dump(mode="json")
    for step in payload["steps"]:
        change = changes.get(step["step_id"])
        if change is None:
            continue
        work = change.processing_min if change.processing_min is not None else step["processing_min"] * (change.processing_factor if change.processing_factor is not None else 1)
        wait = change.waiting_min if change.waiting_min is not None else step["waiting_min"] * (change.waiting_factor if change.waiting_factor is not None else 1)
        policy = Policy(step["automation_policy"])
        automated = change.technology not in (Technology.manual, Technology.none)
        if policy == Policy.manual_only and (automated or work < step["processing_min"]):
            raise ValueError(f"{step['step_id']}: manual_only — только manual/none, без сокращения активного времени")
        if (policy == Policy.human_review and automated) or change.technology == Technology.ocr_llm_human_review:
            if not (change.human_control or "").strip() or (step["processing_min"] > 0 and work <= 0):
                raise ValueError(f"{step['step_id']}: human_review — укажите механизм human_control и оставьте время проверки")
        step["processing_min"], step["waiting_min"] = work, wait
    context = assumptions.comparison_context
    if context.monthly_volume is not None:
        payload["monthly_volume"] = context.monthly_volume
    if context.hourly_cost_rub is not None:
        payload["hourly_cost_rub"] = context.hourly_cost_rub
    return Process.model_validate(payload)


def compare(process: Process, assumptions: Assumptions) -> dict:
    to_be = apply_assumptions(process, assumptions)
    base = process.model_dump(mode="json")
    base.update(monthly_volume=to_be.monthly_volume, hourly_cost_rub=to_be.hourly_cost_rub)
    before = calculate_kpi(Process.model_validate(base))
    after = calculate_kpi(to_be)
    return {"as_is": before.model_dump(), "to_be": after.model_dump(),
            "saved_hours": before.labor_hours - after.labor_hours,
            "gross_saving_rub": before.labor_cost_rub - after.labor_cost_rub,
            "cycle_reduction_min": before.cycle_minutes - after.cycle_minutes,
            "active_reduction_percent": (before.active_minutes-after.active_minutes)/before.active_minutes*100 if before.active_minutes else None,
            "cycle_reduction_percent": (before.cycle_minutes-after.cycle_minutes)/before.cycle_minutes*100 if before.cycle_minutes else None,
            "effect_status": "Гипотеза. Валовая экономия до внедрения и сопровождения; не ROI"}


def export_bundle(process: Process, scenario: Assumptions) -> str:
    return json.dumps({"original_as_is": process.model_dump(mode="json", exclude_none=True),
                       "scenario": scenario.model_dump(mode="json", exclude_none=True),
                       "to_be": apply_assumptions(process, scenario).model_dump(mode="json", exclude_none=True),
                       "metrics": compare(process, scenario)}, ensure_ascii=False, indent=2, allow_nan=False)
