"""Provisional contract based on the brief; replace against official schema when supplied."""
import math
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Policy(str, Enum):
    allow = "allow"
    human_review = "human_review"
    manual_only = "manual_only"


class Technology(str, Enum):
    manual = "manual"
    rules = "rules"
    api = "api"
    rpa = "rpa"
    genai = "genai"
    ml = "ml"


class Step(Contract):
    step_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    role: str = Field(min_length=1)
    action_type: str = Field(min_length=1)
    processing_min: float = Field(ge=0)
    waiting_min: float = Field(ge=0)
    error_rate: float | None = Field(default=None, ge=0, le=1)
    automation_policy: Policy
    next_steps: list[str] = Field(default_factory=list)


class Process(Contract):
    process_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    monthly_volume: int = Field(ge=0, strict=True)
    hourly_cost_rub: float = Field(ge=0)
    steps: list[Step] = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def valid_graph(self):
        ids = [s.step_id for s in self.steps]
        if len(set(ids)) != len(ids):
            raise ValueError("Повторяющийся step_id")
        adjacency = {s.step_id: s.next_steps for s in self.steps}
        indegree = dict.fromkeys(ids, 0)
        for step in self.steps:
            if len(set(step.next_steps)) != len(step.next_steps):
                raise ValueError(f"{step.step_id}: повторная связь next_steps")
            for target in step.next_steps:
                if target not in adjacency:
                    raise ValueError(f"{step.step_id}: неизвестный next_steps {target}")
                indegree[target] += 1
        queue = [i for i in ids if indegree[i] == 0]
        visited = 0
        while queue:
            source = queue.pop()
            visited += 1
            for target in adjacency[source]:
                indegree[target] -= 1
                if indegree[target] == 0:
                    queue.append(target)
        if visited != len(ids):
            raise ValueError("Циклы не поддерживаются: нужен ациклический граф")
        return self


class StepAssumption(Contract):
    processing_min: float = Field(ge=0)
    waiting_min: float = Field(ge=0)
    technology: Technology = Technology.manual
    human_control: bool = True


class Assumptions(Contract):
    steps: dict[str, StepAssumption] = Field(default_factory=dict)
    monthly_volume: int | None = Field(default=None, ge=0, strict=True)
    hourly_cost_rub: float | None = Field(default=None, ge=0)
    # Branch probabilities are absent from the source contract. Explicit opt-in only.
    all_steps_once: bool = False
    source: str = "Пользовательская гипотеза; эффект не подтверждён"


class KPIResult(Contract):
    active_minutes: float
    waiting_minutes: float
    cycle_minutes: float
    labor_hours: float
    labor_cost_rub: float
    calculation_basis: str


class Recommendation(Contract):
    step_id: str
    problem: str
    evidence: list[str]
    technology: Technology
    rationale: str
    limitations: list[str]
    assumptions: list[str]
    risks: list[str]
    proposed: StepAssumption
