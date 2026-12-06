import copy
import json
from decimal import Decimal

import pytest

from core import (
    ValidationError, demo_process, new_scenario, metrics, edit_step,
    validate_process, validate_scenario, recommendations, load_scenario, save_scenario,
    is_linear,
)


def control_scenario():
    scenario = new_scenario(demo_process())
    active, waiting = [3, 8, 4, 15, 10, 2], [6, 25, 5, 50, 115, 5]
    tech = ["API", "OCR + проверка", "Правила", "Вручную", "Вручную", "API"]
    for i, step in enumerate(scenario["as_is"]["steps"]):
        edit_step(scenario, step["step_id"], active[i], waiting[i], tech[i],
                  2 if i == 1 else 0, "Сверка с документом" if i == 1 else "",
                  "Контрольные допущения примера; ожидание задано отдельно.")
    return scenario


def test_reference_calculations():
    scenario = control_scenario()
    before = metrics(scenario["as_is"])
    after = metrics(scenario["to_be"])
    assert (before["active"], before["waiting"], before["cycle"]) == (68, 245, 313)
    assert (after["active"], after["waiting"], after["cycle"]) == (42, 206, 248)
    assert before["cost"] - after["cost"] == Decimal("520000")
    assert round(before["hours"] - after["hours"], 2) == Decimal("433.33")


def test_volume_and_rate_do_not_change_operation_duration():
    process = demo_process()
    base = metrics(process)
    doubled = metrics(process, volume=2000)
    expensive = metrics(process, rate=1500)
    assert round(doubled["hours"], 12) == round(2 * base["hours"], 12)
    assert expensive["cost"] == base["cost"] * Decimal("1.25")
    assert doubled["cycle"] == expensive["cycle"] == base["cycle"]


def test_waiting_does_not_count_as_labor():
    scenario = new_scenario(demo_process())
    edit_step(scenario, "S1", 8, 0, "Вручную", 0, "", "Гипотеза устранения очереди")
    assert metrics(scenario["as_is"])["cost"] == metrics(scenario["to_be"])["cost"]
    assert metrics(scenario["as_is"])["cycle"] - metrics(scenario["to_be"])["cycle"] == 12


@pytest.mark.parametrize("field,value", [("monthly_volume", -1), ("monthly_volume", True), ("monthly_volume", 10**400), ("hourly_cost_rub", float("nan")), ("name", ""), ("steps", []), ("process_id", 42)])
def test_invalid_process_fields(field, value):
    process = demo_process()
    process[field] = value
    with pytest.raises(ValidationError):
        validate_process(process)


@pytest.mark.parametrize("field,value", [("processing_min", -1), ("waiting_min", float("inf")), ("error_rate", 1.1), ("automation_policy", []), ("next_steps", "S2"), ("next_steps", ["missing"]), ("next_steps", ["S2", "S2"])])
def test_invalid_step_fields(field, value):
    process = demo_process()
    process["steps"][0][field] = value
    with pytest.raises(ValidationError):
        validate_process(process)


def test_duplicate_ids_and_cycles():
    process = demo_process()
    process["steps"][1]["step_id"] = "S1"
    with pytest.raises(ValidationError, match="Повторяется"):
        validate_process(process)
    process = demo_process()
    process["steps"][-1]["next_steps"] = ["S1"]
    with pytest.raises(ValidationError, match="цикл"):
        validate_process(process)


@pytest.mark.parametrize("technology,active", [("API", 15), ("Вручную", 14)])
def test_manual_only_cannot_be_automated(technology, active):
    scenario = new_scenario(demo_process())
    with pytest.raises(ValidationError, match="manual_only"):
        edit_step(scenario, "S4", active, 60, technology, 0, "", "Гипотеза")


@pytest.mark.parametrize("review,method,active", [(0, "Сверка", 8), (2, "", 8), (9, "Сверка", 8)])
def test_human_review_requires_mechanism_and_time(review, method, active):
    scenario = new_scenario(demo_process())
    with pytest.raises(ValidationError, match="проверки"):
        edit_step(scenario, "S2", active, 40, "API", review, method, "Гипотеза")


def test_review_time_is_part_of_active_time():
    scenario = new_scenario(demo_process())
    edit_step(scenario, "S2", 8, 40, "OCR + проверка", 2, "Сверка сотрудником", "Гипотеза")
    assert metrics(scenario["to_be"])["active"] == 58


def test_scenario_round_trip_and_original_immutability(tmp_path):
    process = demo_process()
    original = copy.deepcopy(process)
    scenario = control_scenario()
    target = tmp_path / "сценарий.json"
    save_scenario(target, scenario)
    loaded = load_scenario(target)
    assert loaded == scenario
    assert scenario["as_is"] == original == process
    assert metrics(loaded["to_be"]) == metrics(scenario["to_be"])


@pytest.mark.parametrize("mutation", ["graph", "policy", "missing_reason", "hidden_time", "manual_time"])
def test_reject_tampered_scenario(mutation):
    scenario = control_scenario()
    if mutation == "graph":
        scenario["to_be"]["steps"][0]["next_steps"] = []
    elif mutation == "policy":
        scenario["to_be"]["steps"][3]["automation_policy"] = "allow"
    elif mutation == "missing_reason":
        scenario["edits"]["S1"]["reason"] = ""
    elif mutation == "hidden_time":
        del scenario["edits"]["S1"]
    else:
        scenario["to_be"]["steps"][3]["processing_min"] = 1
    with pytest.raises(ValidationError):
        validate_scenario(scenario)


def test_unknown_ids_and_optimized_process():
    process = demo_process()
    mapping = {s["step_id"]: f"unknown-{i}" for i, s in enumerate(process["steps"])}
    for step in process["steps"]:
        step["step_id"] = mapping[step["step_id"]]
        step["next_steps"] = [mapping[x] for x in step["next_steps"]]
        step["processing_min"] = 1
        step["waiting_min"] = 0
    validate_process(process)
    assert not any(r["change"] for r in recommendations(process))


def test_recommendations_respect_policy_and_do_not_mutate():
    process = demo_process()
    before = copy.deepcopy(process)
    scenario = new_scenario(process)
    for rule in recommendations(process):
        if rule["change"]:
            edit_step(scenario, rule["step_id"], rule["active"], rule["waiting"], rule["technology"],
                      rule["review_min"], rule["review_method"], rule["reason"])
    validate_scenario(scenario)
    assert process == before
    assert scenario["to_be"]["steps"][3] == before["steps"][3]


@pytest.mark.parametrize("content", ['{"name":1,"name":2}', '{"x":NaN}', '{broken', '[]'])
def test_bad_json_files(tmp_path, content):
    path = tmp_path / "bad.json"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ValidationError):
        load_scenario(path)


def test_branched_graph_is_not_labeled_linear():
    process = demo_process()
    process["steps"][0]["next_steps"] = ["S2", "S3"]
    process["steps"][1]["next_steps"] = ["S4"]
    validate_process(process)
    assert not is_linear(process)


def test_zero_volume_and_decimal_calculation():
    process = demo_process()
    assert metrics(process, volume=0)["cost"] == 0
    process["steps"][0]["processing_min"] = 0.1
    process["steps"][1]["processing_min"] = 0.2
    assert metrics(process)["active"] == Decimal("42.3")
