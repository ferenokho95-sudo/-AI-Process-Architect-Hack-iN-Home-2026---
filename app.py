import hashlib
import json
import base64
from pathlib import Path

import pandas as pd
import streamlit as st

from architect.analysis import analyze
from architect.core import DATA, apply_assumptions, compare, empty_scenario, export_bundle, load_process, load_scenario
from architect.models import ComparisonContext, Technology
from architect.visualization import process_dot

st.set_page_config(page_title="AI Process Architect", page_icon="🔴", layout="wide")
st.markdown(f"<style>{(Path(__file__).parent / 'assets/theme.css').read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)
hero_image = base64.b64encode((Path(__file__).parent / "assets/alfa-editorial.jpg").read_bytes()).decode("ascii")
st.markdown('''<div class="product-header"><div class="product-mark">AI</div>
<div class="product-wordmark">Process Architect<span>Hack iN Home 2026</span></div>
<div class="product-status">● Локальный режим</div></div>''', unsafe_allow_html=True)
st.markdown(f'''<section class="editorial-hero"><div class="hero-copy">
<div class="hero-eyebrow">АНАЛИТИКА БИЗНЕС-ПРОЦЕССОВ</div>
<h1>AI Process<br>Architect</h1>
<p>От модели процесса к обоснованным решениям.</p>
<div class="hero-note">Учебный прототип · синтетические данные · LLM выключен</div></div>
<img src="data:image/jpeg;base64,{hero_image}" alt="Объёмная композиция с телефоном на красном фоне из предоставленного референса"></section>''', unsafe_allow_html=True)


def replace_scenario(value):
    st.session_state.scenario = value
    st.session_state.epoch = st.session_state.get("epoch", 0) + 1


def save_override(process, payload):
    scenario = st.session_state.scenario.model_dump(mode="json", exclude_none=True)
    scenario["step_overrides"] = [x for x in scenario["step_overrides"] if x["step_id"] != payload["step_id"]] + [payload]
    replace_scenario(load_scenario(json.dumps(scenario, ensure_ascii=False), process))


with st.sidebar:
    st.markdown('<div class="sidebar-brand">Процессы<b>.</b></div>', unsafe_allow_html=True)
    st.header("Процесс As-Is")
    example = st.selectbox("Учебный пример", ["P001", "P002", "P003"])
    uploaded = st.file_uploader("Или загрузите JSON процесса", type=["json"], key="process_upload")
    st.caption("Загруженный файл имеет приоритет над выбранным примером. Один линейный процесс, до 30 этапов.")
    st.markdown('''<div class="policy-legend"><span><i class="allow"></i>allow · автоматизация допустима</span>
<span><i class="review"></i>human_review · проверяет человек</span>
<span><i class="manual"></i>manual_only · ручной этап</span></div>''', unsafe_allow_html=True)

raw = uploaded.getvalue() if uploaded else (DATA / f"processes/{example}.json").read_bytes()
fingerprint = hashlib.sha256(raw).hexdigest()
try:
    process = load_process(raw)
except ValueError as exc:
    # Do not keep a previous result visible under a failed new upload.
    st.session_state.pop("fingerprint", None)
    st.session_state.pop("scenario", None)
    st.error(str(exc))
    st.stop()

if st.session_state.get("fingerprint") != fingerprint:
    st.session_state.fingerprint = fingerprint
    replace_scenario(empty_scenario(process))

st.subheader(process.name)
st.caption(process.description)
analysis = analyze(process)

with st.sidebar:
    st.divider()
    st.header("Сценарий To-Be")
    if st.button("Сбросить сценарий", width="stretch"):
        replace_scenario(empty_scenario(process))
        st.rerun()
    if example == "P001" and not uploaded and st.button("Контрольный To-Be из пакета", width="stretch"):
        replace_scenario(load_scenario((DATA / "scenario_P001_to_be.json").read_bytes(), process))
        st.rerun()
    scenario_file = st.file_uploader("JSON сценария To-Be", type=["json"], key=f"scenario_upload_{fingerprint}")
    if st.button("Применить файл сценария", disabled=scenario_file is None):
        try:
            replace_scenario(load_scenario(scenario_file.getvalue(), process))
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))
    epoch = st.session_state.epoch
    scenario = st.session_state.scenario
    context = scenario.comparison_context
    st.caption("Единый контекст сравнения — для As-Is и To-Be")
    volume = st.number_input("Заявок в месяц", min_value=1, value=context.monthly_volume or process.monthly_volume, step=1, key=f"volume_{epoch}")
    rate = st.number_input("Стоимость часа, ₽", min_value=0.0, value=float(context.hourly_cost_rub if context.hourly_cost_rub is not None else process.hourly_cost_rub), key=f"rate_{epoch}")
    scenario.comparison_context = ComparisonContext(monthly_volume=volume, hourly_cost_rub=rate)
    if volume != process.monthly_volume or rate != process.hourly_cost_rub:
        st.info("Активны сценарные объём/ставка для обеих моделей")
        if st.button("Вернуть исходные объём и ставку"):
            scenario.comparison_context = ComparisonContext()
            replace_scenario(scenario)
            st.rerun()

try:
    metrics = compare(process, scenario)
    to_be = apply_assumptions(process, scenario)
except ValueError as exc:
    st.error(str(exc))
    st.stop()

cards = st.columns(4)
cards[0].metric("Цикл To-Be, мин", f"{metrics['to_be']['cycle_minutes']:.2f}", f"{-metrics['cycle_reduction_min']:.2f}", delta_color="inverse")
cards[1].metric("Работа To-Be, мин", f"{metrics['to_be']['active_minutes']:.2f}")
cards[2].metric("Высвобождение, ч/мес", f"{metrics['saved_hours']:.2f}")
cards[3].metric("Валовая экономия, ₽/мес", f"{metrics['gross_saving_rub']:,.2f}")
st.warning(metrics["effect_status"])
as_tab, analysis_tab, to_tab, analytics_tab, export_tab = st.tabs(["As-Is • факты", "Анализ • рекомендации", "To-Be • допущения", "Аналитика", "Экспорт и методика"])

with as_tab:
    map_column, facts_column = st.columns([1, 1.3])
    with map_column:
        st.markdown("### Карта процесса")
        st.graphviz_chart(process_dot(process), width="content")
    with facts_column:
        st.markdown("### Показатели этапов")
        st.dataframe(pd.DataFrame([{
            "Этап": s.name, "Роль": s.role, "Работа, мин": s.processing_min,
            "Ожидание, мин": s.waiting_min, "Политика": s.automation_policy.value,
        } for s in process.steps]), hide_index=True, width="stretch")
        with st.expander("Детали расчёта As-Is"):
            st.json(metrics["as_is"])
        st.caption("Метрики As-Is показаны в едином контексте сравнения. Исходный загруженный JSON доступен в экспорте.")

with analysis_tab:
    st.info(analysis["verdict"])
    for observation in analysis["observations"]:
        with st.expander(f"Наблюдение • {observation['step_id']}"):
            st.write(observation)
    for rec in analysis["recommendations"]:
        with st.container(border=True):
            st.markdown(f"**{rec.step_id} · {rec.technology.value}**")
            st.write(rec.problem)
            st.write("Факты и признаки:", "; ".join(rec.evidence))
            st.write("Обоснование:", rec.rationale)
            st.write("Ограничения:", "; ".join(rec.limitations))
            st.write("Риски:", "; ".join(rec.risks))
            st.write("Допущения:", "; ".join(rec.assumptions))
            if rec.proposed.human_control:
                st.write("Ручной контроль:", rec.proposed.human_control)
            chosen = next((x for x in scenario.step_overrides if x.step_id == rec.step_id), None)
            st.caption("Статус: есть изменение в сценарии" if chosen else "Статус: рекомендация не применена")
            left, right = st.columns(2)
            if left.button("Принять", key=f"accept_{rec.step_id}", type="primary"):
                save_override(process, rec.proposed.model_dump(mode="json", exclude_none=True))
                st.rerun()
            if right.button("Отклонить / убрать изменение", key=f"reject_{rec.step_id}"):
                scenario.step_overrides = [x for x in scenario.step_overrides if x.step_id != rec.step_id]
                replace_scenario(scenario)
                st.rerun()

with to_tab:
    left, right = st.columns(2)
    left.markdown("**As-Is • факты**")
    left.graphviz_chart(process_dot(process), width="content")
    right.markdown("**To-Be • гипотеза**")
    right.graphviz_chart(process_dot(to_be, {x.step_id: x for x in scenario.step_overrides}), width="content")
    st.caption("Каждый этап и каждая связь сохранены. Без принятого предложения параметры не меняются.")
    for step in process.steps:
        change = next((x for x in scenario.step_overrides if x.step_id == step.step_id), None)
        with st.expander(f"{step.step_id} · {step.name} · {step.automation_policy.value}"):
            if change:
                st.write("Текущая технология:", change.technology.value, "—", change.rationale)
                if change.human_control:
                    st.write("Контроль:", change.human_control)
            else:
                st.caption("Без изменения: оснований/принятой рекомендации нет; исходный этап и контроль сохранены.")
            with st.form(f"edit_{epoch}_{step.step_id}"):
                prefix = f"{epoch}_{step.step_id}"
                techs = [x.value for x in Technology]
                tech = st.selectbox("Технология", techs, index=techs.index(change.technology.value if change else "manual"), key=f"tech_{prefix}")
                rationale = st.text_input("Обоснование технологии", value=change.rationale if change else "Ручной этап сохранён", key=f"reason_{prefix}")
                values = {}
                for kind, title in [("processing", "Активная работа"), ("waiting", "Ожидание")]:
                    mode = "Множитель" if change and getattr(change, f"{kind}_factor") is not None else "Минуты" if change and getattr(change, f"{kind}_min") is not None else "Без изменения"
                    selection = st.selectbox(title, ["Без изменения", "Минуты", "Множитель"], index=["Без изменения", "Минуты", "Множитель"].index(mode), key=f"mode_{kind}_{prefix}")
                    original = getattr(step, f"{kind}_min")
                    direct = getattr(change, f"{kind}_min") if change else None
                    factor = getattr(change, f"{kind}_factor") if change else None
                    # Forms need all controls visible before submission; mode picks which is used.
                    minutes = st.number_input(f"{title}, мин", min_value=0.0, value=float(direct if direct is not None else original), key=f"min_{kind}_{prefix}")
                    multiplier = st.number_input(f"{title}: коэффициент от As-Is", min_value=0.0, value=float(factor if factor is not None else 1), key=f"factor_{kind}_{prefix}")
                    explanation = st.text_input(f"{title}: отдельное допущение", value=(getattr(change, f"{kind}_assumption") or "") if change else "", key=f"assumption_{kind}_{prefix}")
                    if selection != "Без изменения":
                        values[f"{kind}_min" if selection == "Минуты" else f"{kind}_factor"] = minutes if selection == "Минуты" else multiplier
                        values[f"{kind}_assumption"] = explanation
                control = st.text_input("Кто и как проверяет результат (human_control)", value=(change.human_control or "") if change else "", key=f"control_{prefix}")
                if st.form_submit_button("Сохранить параметры этапа"):
                    try:
                        payload = dict(step_id=step.step_id, technology=tech, rationale=rationale, **values)
                        if control.strip():
                            payload["human_control"] = control
                        save_override(process, payload)
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))

with analytics_tab:
    from architect.analytics import pareto, sensitivity
    st.subheader("Парето времени As-Is")
    table = pd.DataFrame(pareto(process))
    st.bar_chart(table.set_index("name")[["processing_min", "waiting_min"]])
    st.dataframe(table, hide_index=True)
    st.subheader("Чувствительность валовой экономии к объёму и ставке")
    st.dataframe(pd.DataFrame(sensitivity(process, scenario)), hide_index=True)
    st.caption("What-if: изменяйте контекст в боковой панели и параметры/коэффициенты во вкладке To-Be. Отрицательная экономия означает ухудшение.")

with export_tab:
    st.download_button("Скачать полный отчёт JSON", export_bundle(process, scenario), "process_report.json", "application/json")
    st.download_button("Скачать сценарий To-Be (повторный импорт)", scenario.model_dump_json(indent=2, exclude_none=True), "scenario_to_be.json", "application/json")
    st.download_button("Скачать исходный JSON без изменений", raw, "original_as_is.json", "application/json")
    st.markdown("`active = Σ processing_min`; `waiting = Σ waiting_min`; `cycle = active + waiting`; `hours = volume × active / 60`; `cost = hours × rate`; `gross_saving = cost_as_is − cost_to_be`.")
    st.write("Ожидание не входит в стоимость труда. error_rate используется только для диагностики. Промежуточного округления нет. Машинные и человеческие минуты учитываются одинаково по учебной методике.")
    st.write("Изменения рассчитаны от исходного снимка; общий объём и ставка применяются к обеим моделям. Граф фиксирован. Коэффициенты — гипотезы команды; контрольный сценарий — проверочные параметры организаторов.")
