"""Contracts aligned with the supplied official schemas."""
from enum import Enum
from typing import Optional, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Policy(str, Enum):
    allow = "allow"
    human_review = "human_review"
    manual_only = "manual_only"


class Technology(str, Enum):
    manual = "manual"
    rules_api = "rules_api"
    rpa = "rpa"
    classic_ml = "classic_ml"
    ocr_llm_human_review = "ocr_llm_human_review"
    llm_assistant = "llm_assistant"
    template_automation = "template_automation"
    none = "none"


class Step(Contract):
    step_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    role: str = Field(min_length=1)
    action_type: Literal['data_entry', 'document_analysis', 'rule_check', 'data_lookup', 'expert_judgment', 'approval', 'notification', 'reporting', 'other']
    processing_min: float = Field(ge=0)
    waiting_min: float = Field(ge=0)
    error_rate: Optional[float] = Field(default=None, ge=0, le=1)
    description: str = ""
    automation_policy: Policy
    next_steps: list[str] = Field(default_factory=list)


class Process(Contract):
    process_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    description: str = ""
    monthly_volume: int = Field(ge=1)
    hourly_cost_rub: float = Field(ge=0)
    steps: list[Step] = Field(min_length=1, max_length=30)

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
        for i, step in enumerate(self.steps):
            expected = [ids[i+1]] if i < len(ids)-1 else []
            if step.next_steps != expected:
                raise ValueError(f"{step.step_id}: требуется линейная цепочка в порядке steps; ожидается next_steps={expected}")
        return self


class StepAssumption(Contract):
    step_id: str = Field(min_length=1)
    technology: Technology
    rationale: str = Field(min_length=1)
    processing_min: Optional[float] = Field(default=None, ge=0)
    waiting_min: Optional[float] = Field(default=None, ge=0)
    processing_factor: Optional[float] = Field(default=None, ge=0)
    waiting_factor: Optional[float] = Field(default=None, ge=0)
    processing_assumption: Optional[str] = Field(default=None, min_length=1)
    waiting_assumption: Optional[str] = Field(default=None, min_length=1)
    human_control: Optional[str] = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def exclusive_modes(self):
        for kind in ("processing", "waiting"):
            direct, factor = f"{kind}_min", f"{kind}_factor"
            if direct in self.model_fields_set and factor in self.model_fields_set:
                raise ValueError(f"{self.step_id}: задайте либо {direct}, либо {factor}")
            if (direct in self.model_fields_set or factor in self.model_fields_set) and not (getattr(self, f"{kind}_assumption") or "").strip():
                raise ValueError(f"{self.step_id}: нужно объяснение {kind}_assumption")
        if not self.rationale.strip():
            raise ValueError("Нужно непустое обоснование технологии")
        return self


class ComparisonContext(Contract):
    monthly_volume: Optional[int] = Field(default=None, ge=1)
    hourly_cost_rub: Optional[float] = Field(default=None, ge=0)


class Assumptions(Contract):
    scenario_id: str = Field(min_length=1)
    process_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    note: str = "Гипотеза; эффект не подтверждён"
    comparison_context: ComparisonContext = Field(default_factory=ComparisonContext)
    step_overrides: list[StepAssumption] = Field(default_factory=list)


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
