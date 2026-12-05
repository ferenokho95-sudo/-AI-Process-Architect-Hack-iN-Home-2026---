from architect.core import compare
from architect.models import ComparisonContext


def pareto(process):
    steps = sorted(process.steps, key=lambda x: x.processing_min + x.waiting_min, reverse=True)
    total = sum(s.processing_min + s.waiting_min for s in steps)
    cumulative = 0
    result = []
    for s in steps:
        cumulative += s.processing_min + s.waiting_min
        result.append(dict(step_id=s.step_id, name=s.name, processing_min=s.processing_min,
                           waiting_min=s.waiting_min, cumulative_percent=cumulative/total*100 if total else 0))
    return result


def sensitivity(process, scenario):
    context = scenario.comparison_context
    volume = context.monthly_volume or process.monthly_volume
    rate = context.hourly_cost_rub if context.hourly_cost_rub is not None else process.hourly_cost_rub
    rows = []
    for multiplier in [0.8, 1.0, 1.2]:
        for variable in ["monthly_volume", "hourly_cost_rub"]:
            trial = scenario.model_copy(deep=True)
            trial.comparison_context = ComparisonContext(monthly_volume=max(1, round(volume*multiplier)) if variable == "monthly_volume" else volume,
                                                         hourly_cost_rub=rate*multiplier if variable == "hourly_cost_rub" else rate)
            rows.append(dict(parameter=variable, multiplier=multiplier,
                             volume=trial.comparison_context.monthly_volume,
                             rate=trial.comparison_context.hourly_cost_rub,
                             gross_saving_rub=compare(process, trial)["gross_saving_rub"]))
    return rows
