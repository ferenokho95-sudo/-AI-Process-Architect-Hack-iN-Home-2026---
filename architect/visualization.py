from graphviz import Digraph

from architect.models import Process


def process_dot(process: Process, overrides=None) -> str:
    overrides = overrides or {}
    dot = Digraph()
    dot.attr(rankdir="TB", bgcolor="transparent", nodesep="0.35", ranksep="0.35")
    dot.attr("node", shape="box", style="rounded,filled", fontname="Arial", fontsize="11", color="#dadada", fontcolor="#171717", penwidth="1", margin="0.22,0.18")
    dot.attr("edge", color="#9b9b9b", arrowsize="0.7")
    colors = {"allow": "#f2f5f7", "human_review": "#fff3e8", "manual_only": "#ffe6e3"}
    # Internal node IDs prevent arbitrary uploaded identifiers from being interpreted as DOT ports.
    ids = {s.step_id: f"node{i}" for i, s in enumerate(process.steps)}
    for step in process.steps:
        change = overrides.get(step.step_id)
        technology = change.technology.value if change else "без изменения"
        label = f"{step.step_id} · {step.name}\n{step.role}\nРабота {step.processing_min:g} / ожидание {step.waiting_min:g} мин\n{technology} · {step.automation_policy.value}"
        dot.node(ids[step.step_id], label=label, fillcolor=colors[step.automation_policy.value])
    for step in process.steps:
        for target in step.next_steps:
            dot.edge(ids[step.step_id], ids[target])
    return dot.source
