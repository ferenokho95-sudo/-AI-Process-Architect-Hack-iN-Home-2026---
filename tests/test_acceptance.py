import json

import pytest

from architect.analysis import analyze
from architect.analytics import pareto, sensitivity
from architect.core import DATA, apply_assumptions, calculate_kpi, compare, empty_scenario, export_bundle, graph, load_process, load_scenario


def process(name="P001"):
    return load_process((DATA / f"processes/{name}.json").read_bytes())


def control(p):
    return load_scenario((DATA / "scenario_P001_to_be.json").read_bytes(), p)


def scenario(p, overrides, **kwargs):
    payload = dict(scenario_id="test", process_id=p.process_id, name="Тест", step_overrides=overrides, **kwargs)
    return load_scenario(json.dumps(payload), p)


def override(**kwargs):
    return dict(step_id="s2", technology="manual", rationale="Тестовая гипотеза", **kwargs)


def test_P01_T01_import_graph():
    g = graph(process())
    assert len(g) == 6 and g.number_of_edges() == 5


@pytest.mark.parametrize("name", ["P001", "P002", "P003"])
def test_P02_P08_T02_T09_official_metrics(name):
    expected = json.loads((DATA / "tests/expected_public_metrics.json").read_text())
    actual = calculate_kpi(process(name)).model_dump()
    values = expected[f"{name}_as_is"]
    for key in ["active_minutes", "waiting_minutes", "cycle_minutes"]:
        assert actual[key] == pytest.approx(values[key], abs=0.01)
    assert actual["labor_hours"] == pytest.approx(values["monthly_labor_hours"], abs=0.01)
    assert actual["labor_cost_rub"] == pytest.approx(values["monthly_labor_cost_rub"], abs=0.01)


def test_P03_T03_control_and_original_snapshot():
    p = process()
    original = p.model_dump_json()
    s = control(p)
    result = compare(p, s)
    assert result["to_be"]["active_minutes"] == 42
    assert result["to_be"]["waiting_minutes"] == 206
    assert result["to_be"]["cycle_minutes"] == 248
    assert result["saved_hours"] == pytest.approx(433.333333, abs=0.01)
    assert result["gross_saving_rub"] == pytest.approx(520000, abs=0.01)
    assert result["active_reduction_percent"] == pytest.approx(38.2353, abs=0.001)
    assert p.model_dump_json() == original
    to = apply_assumptions(p, s)
    for before, after in zip(p.steps, to.steps):
        for field in ["step_id", "name", "role", "action_type", "automation_policy", "next_steps"]:
            assert getattr(before, field) == getattr(after, field)


def test_P04_P05_T04_T05_common_context():
    p = process()
    s = control(p)
    before = compare(p, s)
    s.comparison_context.monthly_volume = 2000
    s.comparison_context.hourly_cost_rub = 1500
    after = compare(p, s)
    for state in ["as_is", "to_be"]:
        assert after[state]["labor_hours"] == before[state]["labor_hours"] * 2
        assert after[state]["labor_cost_rub"] == pytest.approx(before[state]["labor_cost_rub"] * 2.5)
        assert after[state]["cycle_minutes"] == before[state]["cycle_minutes"]
    assert (p.monthly_volume, p.hourly_cost_rub) == (1000, 1200)


@pytest.mark.parametrize("kind", ["negative", "unknown", "duplicate", "cycle", "branch", "order", "type", "extra", "null", "bool"])
def test_P06_P07_T06_invalid_model(kind):
    payload = json.loads((DATA / "processes/P001.json").read_text(encoding="utf-8-sig"))
    if kind == "negative": payload["steps"][0]["processing_min"] = -1
    if kind == "unknown": payload["steps"][0]["next_steps"] = ["missing"]
    if kind == "duplicate": payload["steps"][1]["step_id"] = "s1"
    if kind == "cycle": payload["steps"][-1]["next_steps"] = ["s1"]
    if kind == "branch": payload["steps"][0]["next_steps"] = ["s2", "s3"]
    if kind == "order": payload["steps"][0], payload["steps"][1] = payload["steps"][1], payload["steps"][0]
    if kind == "type": payload["steps"][0]["processing_min"] = "8"
    if kind == "extra": payload["secret"] = 1
    if kind == "null": payload["steps"][0]["error_rate"] = None
    if kind == "bool": payload["monthly_volume"] = True
    with pytest.raises(ValueError):
        load_process(json.dumps(payload))


@pytest.mark.parametrize("raw", ['{', '{"x":1,"x":2}', '{"x":NaN}', b'\xff'])
def test_T06_invalid_json(raw):
    with pytest.raises(ValueError): load_process(raw)


def test_P09_T10_no_change():
    result = analyze(process("P003"))
    assert not result["recommendations"]
    assert "Менять не нужно" in result["verdict"]


def test_P10_manual_only():
    p = process()
    with pytest.raises(ValueError, match="manual_only"):
        scenario(p, [dict(step_id="s4", technology="rules_api", rationale="Автоматизация")])
    with pytest.raises(ValueError, match="manual_only"):
        scenario(p, [dict(step_id="s4", technology="manual", rationale="Тест", processing_min=1, processing_assumption="Тест")])
    s = scenario(p, [dict(step_id="s5", technology="manual", rationale="Согласование человеком", waiting_min=100, waiting_assumption="Изменение графика очереди руководителя")])
    assert apply_assumptions(p, s).steps[4].waiting_min == 100


@pytest.mark.parametrize("kind", ["processing", "waiting"])
def test_P11_exclusive_modes(kind):
    with pytest.raises(ValueError):
        scenario(process(), [override(**{f"{kind}_min": 1, f"{kind}_factor": 0.5, f"{kind}_assumption": "Тест"})])


def test_P12_factor_idempotence():
    p = process()
    s = scenario(p, [override(processing_factor=0.5, processing_assumption="Гипотеза")])
    assert apply_assumptions(p, s).steps[1].processing_min == 9
    assert apply_assumptions(p, s).steps[1].processing_min == 9
    assert p.steps[1].processing_min == 18


@pytest.mark.parametrize("kind", ["unknown", "duplicate", "foreign"])
def test_P13_bad_scenario(kind):
    p = process()
    payload = empty_scenario(p).model_dump(mode="json", exclude_none=True)
    if kind == "foreign": payload["process_id"] = "foreign"
    if kind == "unknown": payload["step_overrides"] = [dict(step_id="missing", technology="none", rationale="Тест")]
    if kind == "duplicate": payload["step_overrides"] = [override(), override()]
    with pytest.raises(ValueError): load_scenario(json.dumps(payload), p)


def test_P14_T07_human_review():
    p = process()
    with pytest.raises(ValueError, match="human_review"):
        scenario(p, [dict(step_id="s2", technology="rules_api", rationale="Тест")])
    s = scenario(p, [dict(step_id="s2", technology="rules_api", rationale="Тест", human_control="Специалист подтверждает сверку по оригиналу")])
    assert apply_assumptions(p, s).steps[1].automation_policy.value == "human_review"


def test_P15_waiting_separate():
    p = process()
    with pytest.raises(ValueError): scenario(p, [override(waiting_min=1)])
    s = scenario(p, [override(processing_factor=0.5, processing_assumption="Гипотеза")])
    assert apply_assumptions(p, s).steps[1].waiting_min == 40


def test_T08_rules_and_all_recommendations_valid():
    for name in ["P001", "P002", "P003"]:
        p = process(name)
        recommendations = analyze(p)["recommendations"]
        for rec in recommendations:
            scenario(p, [rec.proposed.model_dump(mode="json", exclude_none=True)])
        if name == "P001":
            assert next(r for r in recommendations if r.step_id == "s3").technology.value == "rules_api"


def test_P16_reset_export_roundtrip():
    p = process()
    exported = json.loads(export_bundle(p, control(p)))
    s = load_scenario(json.dumps(exported["scenario"]), p)
    assert compare(p, s)["gross_saving_rub"] == 520000
    assert compare(p, empty_scenario(p))["gross_saving_rub"] == 0
    assert load_process(json.dumps(exported["original_as_is"])).model_dump() == p.model_dump()


def test_T09_unseen_process_without_hardcoded_ids():
    payload = dict(process_id="unseen", name="Новый тест", monthly_volume=7, hourly_cost_rub=90, steps=[
        dict(step_id="arbitrary:id", name="Новая операция", role="Тест", action_type="other", processing_min=3.25, waiting_min=1.5, automation_policy="allow", next_steps=[])])
    p = load_process(json.dumps(payload))
    assert calculate_kpi(p).cycle_minutes == 4.75
    assert calculate_kpi(p).labor_cost_rub == pytest.approx(34.125)


def test_zero_base_and_worsening():
    p = process("P003")
    s = scenario(p, [dict(step_id="s1", technology="manual", rationale="Нагрузка", processing_factor=2, processing_assumption="Дополнительная работа")])
    assert compare(p, s)["gross_saving_rub"] < 0
    assert pareto(p)[-1]["cumulative_percent"] == pytest.approx(100)
    before = s.model_dump_json()
    assert len(sensitivity(p, s)) == 6
    assert s.model_dump_json() == before
