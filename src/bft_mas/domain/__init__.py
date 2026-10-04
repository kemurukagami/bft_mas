"""Immutable planning contracts; no solver, storage, or transport dependencies."""

from dataclasses import dataclass, fields, is_dataclass
from datetime import datetime
from enum import StrEnum
from hashlib import sha256
import json
from typing import Any


class InputError(ValueError):
    def __init__(self, path: str, message: str):
        self.path = path
        self.message = message
        super().__init__(f"{path}: {message}")


class Mode(StrEnum):
    DIRECT = "direct"
    CFT = "cft"
    BFT = "bft"


def committee_size(mode: Mode, f: int) -> int:
    if type(f) is not int or f < 0:
        raise ValueError("fault tolerance must be a nonnegative integer")
    if mode == Mode.DIRECT:
        if f:
            raise ValueError("direct mode cannot tolerate positive f")
        return 1
    if mode == Mode.CFT:
        return 2 * f + 1
    if mode == Mode.BFT:
        return 3 * f + 1
    raise ValueError(f"unknown mode: {mode}")


@dataclass(frozen=True)
class Location:
    latitude: float
    longitude: float


@dataclass(frozen=True)
class AgentSpec:
    agent_id: str
    version: int
    skills: frozenset[str]
    capacity_slots: int
    available_slots: int
    modes: frozenset[Mode]
    executors: frozenset[str]
    result_policies: frozenset[str]
    location: Location
    public_identity: str
    available: bool
    last_heartbeat: datetime


@dataclass(frozen=True)
class TaskSpec:
    task_id: str
    version: int
    required_skills: frozenset[str]
    input_ref: str
    input_digest: str
    budget: int
    deadline_at: datetime
    allowed_modes: frozenset[Mode]
    fault_tolerance: int
    executor: str
    result_policy: str


@dataclass(frozen=True)
class ExecutionQuote:
    task_id: str
    agent_id: str
    version: int
    compute_cost: int
    communication_costs: tuple[tuple[Mode, int], ...]
    execution_ms: int
    expires_at: datetime


@dataclass(frozen=True)
class Distance:
    agent_a: str
    agent_b: str
    value: int


@dataclass(frozen=True)
class Config:
    credit_unit: str
    distance_unit: str
    lambda_numerator: int
    lambda_denominator: int
    setup_ms: int
    agreement_ms: tuple[tuple[Mode, int], ...]
    bound_provenance: str
    heartbeat_max_age_ms: int
    generation_limit: int
    solver_time_limit_ms: int
    seed: int
    accept_feasible: bool


@dataclass(frozen=True)
class PlanningSnapshot:
    schema_version: int
    planning_time: datetime
    skills: frozenset[str]
    agents: tuple[AgentSpec, ...]
    tasks: tuple[TaskSpec, ...]
    quotes: tuple[ExecutionQuote, ...]
    distances: tuple[Distance, ...]
    config: Config
    estimator_version: str = "fixed-v1"
    distance_estimator_version: str = "wgs84-geographiclib-2.1-nearest-meter-v1"

    @property
    def snapshot_id(self) -> str:
        return stable_id(self)


@dataclass(frozen=True)
class Candidate:
    candidate_id: str
    task_id: str
    members: tuple[str, ...]
    mode: Mode
    f: int
    compute_cost: int
    communication_cost: int
    total_cost: int
    diameter: int
    latency_ms: int
    quote_references: tuple[tuple[str, str, int], ...]
    scaled_objective: int


@dataclass(frozen=True)
class CandidateReport:
    task_id: str
    candidates: tuple[Candidate, ...]
    estimated_groups: tuple[tuple[Mode, int], ...]
    agent_rejections: tuple[tuple[str, int], ...]
    group_rejections: tuple[tuple[str, int], ...]


@dataclass(frozen=True)
class GenerationResult:
    status: str
    reports: tuple[CandidateReport, ...]
    estimated_groups: int
    group_limit: int
    candidate_search_complete: bool
    duration_ms: float


@dataclass(frozen=True)
class Objective:
    monetary_cost: int
    diameter_sum: int
    distance_penalty_numerator: int
    distance_penalty_denominator: int
    scaled_total: int
    scale: int


def objective(selected: tuple[Candidate, ...], config: Config) -> Objective:
    cost = sum(c.total_cost for c in selected)
    diameter = sum(c.diameter for c in selected)
    p, q = config.lambda_numerator, config.lambda_denominator
    return Objective(cost, diameter, p * diameter, q, q * cost + p * diameter, q)


@dataclass(frozen=True)
class AssignmentPlan:
    snapshot_id: str
    selected: tuple[Candidate, ...]
    objective: Objective


@dataclass(frozen=True)
class ValidationReport:
    valid: bool
    errors: tuple[str, ...]


@dataclass(frozen=True)
class SolveResult:
    status: str
    native_status: str | None = None
    plan: AssignmentPlan | None = None
    scaled_bound: float | None = None
    gap: float | None = None
    duration_ms: float = 0.0
    solver_version: str | None = None
    error: str | None = None


def to_data(value: Any) -> Any:
    if is_dataclass(value):
        return {f.name: to_data(getattr(value, f.name)) for f in fields(value)}
    if isinstance(value, datetime):
        return value.isoformat().replace("+00:00", "Z")
    if isinstance(value, (set, frozenset)):
        return [to_data(v) for v in sorted(value)]
    if isinstance(value, (list, tuple)):
        return [to_data(v) for v in value]
    if isinstance(value, dict):
        return {str(k): to_data(v) for k, v in value.items()}
    return value


def stable_id(value: Any) -> str:
    raw = json.dumps(to_data(value), sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(raw.encode()).hexdigest()
