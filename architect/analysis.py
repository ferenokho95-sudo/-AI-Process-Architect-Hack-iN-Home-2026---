"""Explainable heuristics; no LLM, learned model or forecast is executed."""
from architect.models import Policy, Process, Recommendation, StepAssumption, Technology

# Team assumptions, NOT measured or organizer-prescribed effects.
FACTORS = {
    Technology.rules_api: 0.5,
    Technology.rpa: 0.7,
    Technology.classic_ml: 0.8,
    Technology.ocr_llm_human_review: 0.65,
    Technology.llm_assistant: 0.75,
    Technology.template_automation: 0.4,
}
TECHNOLOGIES = {
    "data_entry": (Technology.rules_api, "Структурированные поля: правила валидации и интеграция без генеративного решения"),
    "data_lookup": (Technology.rules_api, "Регулярное получение данных: интеграция с источниками; доступность API надо проверить"),
    "rule_check": (Technology.rules_api, "Фиксированные правила проверяются детерминированно; LLM не требуется"),
    "document_analysis": (Technology.ocr_llm_human_review, "Текст документов: извлечение и предварительная проверка с подтверждением сотрудником"),
    "reporting": (Technology.llm_assistant, "Подготовка черновика текста с проверкой цифр по источникам"),
    "notification": (Technology.template_automation, "Стандартное уведомление: шаблон и интеграция"),
}


def analyze(process: Process) -> dict:
    recommendations = []
    observations = []
    total_wait = sum(s.waiting_min for s in process.steps)
    for step in process.steps:
        evidence = [f"Работа: {step.processing_min:g} мин", f"Ожидание: {step.waiting_min:g} мин",
                    f"Тип: {step.action_type}", f"Ограничение: {step.automation_policy.value}"]
        signals = []
        if step.waiting_min >= 10 and step.waiting_min >= step.processing_min:
            share = 100 * step.waiting_min / total_wait if total_wait else 0
            signals.append(f"Очередь/ожидание: {share:.1f}% всего ожидания; причину нужно исследовать")
        if step.error_rate is not None and step.error_rate >= 0.05:
            signals.append(f"Частота ошибок {step.error_rate:.1%} выше порога команды 5%; выборку надо проверить")
        candidate = step.action_type in TECHNOLOGIES and step.processing_min >= 3 and step.role.casefold() != "сервис"
        if candidate:
            signals.append("Повторяемая операция с активным временем от 3 минут")
        if not signals:
            continue
        evidence += signals
        if step.automation_policy == Policy.manual_only or not candidate:
            observations.append({"step_id": step.step_id, "signals": signals,
                                 "decision": "Сохранить ручное действие; изучить причины ожидания/ошибок. Автоматический эффект не назначен."})
            continue
        tech, reason = TECHNOLOGIES[step.action_type]
        control = f"{step.role}: проверяет результат по первоисточнику и подтверждает его до перехода к следующему этапу"
        human_needed = step.automation_policy == Policy.human_review or tech in (Technology.ocr_llm_human_review, Technology.llm_assistant)
        factor = FACTORS[tech]
        proposed = StepAssumption(step_id=step.step_id, technology=tech, rationale=reason,
                                  processing_factor=factor,
                                  processing_assumption=f"Гипотеза команды: исходная работа × {factor}; проверить пилотом, включая труд на контроль",
                                  human_control=control if human_needed else None)
        recommendations.append(Recommendation(
            step_id=step.step_id, problem="; ".join(signals), evidence=evidence,
            technology=tech, rationale=reason,
            limitations=[f"Политика {step.automation_policy.value} сохраняется", "Граф и состав этапов сохраняются", "Наличие API/качество документов пока не проверены"],
            assumptions=[proposed.processing_assumption, "Ожидание без изменений; сокращение требует отдельной организационной гипотезы"],
            risks=["Интеграционные ошибки и стоимость сопровождения", "Ошибки извлечения/генерации; проверка человеком" if human_needed else "Нужны обработка исключений и аудит"],
            proposed=proposed))
    if not recommendations and not observations:
        verdict = "Менять не нужно: по доступным данным нет значимых сигналов; короткие операции и необходимый контроль сохраняются. Это оценка по раскрытым порогам, а не доказательство глобального оптимума."
    elif not recommendations:
        verdict = "Автоматизация не обоснована. Есть сигналы для исследования; текущие параметры сохранены."
    else:
        verdict = "Есть кандидаты для пилота. Эффект — гипотеза; применяйте только принятые рекомендации."
    return {"verdict": verdict, "recommendations": recommendations, "observations": observations,
            "mode": "Детерминированные правила, LLM выключен"}
