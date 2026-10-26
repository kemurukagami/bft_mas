"""Immutable planning contracts; no solver, storage, or transport dependencies."""

from dataclasses import dataclass, field, fields, is_dataclass
from datetime import datetime
from enum import StrEnum
from functools import cached_property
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
    region: str              # derived: the nearest region center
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
    client_location: Location
    client_region: str       # derived: the nearest region center


@dataclass(frozen=True)
class ExecutionQuote:
    task_id: str
    agent_id: str
    version: int
    compute_cost: int
    execution_ms: int
    expires_at: datetime
    # A member's judgments (DEC-102): checking a CFT leader's output, and ranking outputs. Optional, and left out of
    # the identity when absent; the average-case cost model requires them where a committee's path uses them.
    check_ms: int | None = field(default=None, metadata={"omit": None})
    check_cost: int | None = field(default=None, metadata={"omit": None})
    ranking_ms: int | None = field(default=None, metadata={"omit": None})
    ranking_cost: int | None = field(default=None, metadata={"omit": None})


@dataclass(frozen=True)
class Link:
    """Price and one-way latency bound of one message between two regions (region_a <= region_b)."""
    region_a: str
    region_b: str
    message_price: int
    latency_ms: int


@dataclass(frozen=True)
class Region:
    name: str
    location: Location       # the center that locations are assigned to


@dataclass(frozen=True)
class Network:
    regions: tuple[Region, ...]
    orchestrator_location: Location
    orchestrator_region: str     # derived: the nearest region center
    links: tuple[Link, ...]


@dataclass(frozen=True)
class Config:
    credit_unit: str
    setup_ms: int
    agreement_ms: tuple[tuple[Mode, tuple[tuple[int, int], ...]], ...]   # mode -> ((f, processing ms), ...)
    bound_provenance: str
    heartbeat_max_age_ms: int
    generation_limit: int
    solver_time_limit_ms: int
    seed: int
    accept_feasible: bool
    search: str = "auto"     # "exact", "bounded", or "auto": exact up to generation_limit, bounded beyond
    # How committees are priced (DEC-102, DEC-103): the protocols as built, propose, amend, rate and rank, then agree,
    # in their average case (the default) or their worst case; or the legacy Paxos and PBFT prices. Only the legacy
    # model is left out of the identity, so scenarios that name it keep the IDs they had before.
    cost_model: str = field(default="protocols-average-v1", metadata={"omit": "textbook-v1"})
    # Per mille: how often a CFT committee's leader output is rejected (the amendment round runs), and how often a
    # committee changes leader once. Average model only; they change the expected cost, not the deadline check.
    amendment_permille: int = field(default=0, metadata={"omit": 0})
    leader_change_permille: int = field(default=0, metadata={"omit": 0})


@dataclass(frozen=True)
class PlanningSnapshot:
    schema_version: int
    planning_time: datetime
    skills: frozenset[str]
    agents: tuple[AgentSpec, ...]
    tasks: tuple[TaskSpec, ...]
    quotes: tuple[ExecutionQuote, ...]
    network: Network
    config: Config
    estimator_version: str = "protocol-v1"
    region_estimator_version: str = "nearest-center-wgs84-geographiclib-2.1-v1"

    @cached_property
    def snapshot_id(self) -> str:
        # Hashing serializes every record, so compute it once per snapshot object.
        return stable_id(self)


@dataclass(frozen=True)
class Candidate:
    """One committee for one task. Costs are integer credits; the planner minimises total_cost.

    agreement_cost is the planned cost of the consensus messages. For BFT it is the
    primary-centric upper bound; actual_agreement_cost is the exact all-to-all cost.
    """
    candidate_id: str
    task_id: str
    members: tuple[str, ...]
    mode: Mode
    f: int
    leader: str
    compute_cost: int
    orchestration_cost: int
    agreement_cost: int
    result_cost: int
    communication_cost: int
    total_cost: int
    actual_agreement_cost: int
    actual_total_cost: int
    latency_ms: int
    quote_references: tuple[tuple[str, str, int], ...]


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
    planned_cost: int
    actual_cost: int


def objective(selected: tuple[Candidate, ...]) -> Objective:
    return Objective(sum(c.total_cost for c in selected), sum(c.actual_total_cost for c in selected))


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
    bound: float | None = None
    gap: float | None = None
    duration_ms: float = 0.0
    solver_version: str | None = None
    error: str | None = None
    tie_break: str | None = None     # "LEXICOGRAPHIC" when the optimal plan is the one fixed by rule, else "INCOMPLETE"


_FIELD_NAMES: dict[type, tuple[tuple[str, bool, Any], ...]] = {}
PROTOCOLS_AVERAGE = "protocols-average-v1"     # the default: the protocols' fault-free path, plus rates (DEC-102)
PROTOCOLS_WORST = "protocols-worst-v1"         # the protocols' worst case (DEC-99, renamed by DEC-103)
TEXTBOOK = "textbook-v1"                       # legacy: Paxos and PBFT, normal case (superseded by DEC-102)
COST_MODELS = (PROTOCOLS_AVERAGE, PROTOCOLS_WORST, TEXTBOOK)
_KEEP = object()


def to_data(value: Any) -> Any:
    kind = type(value)
    if kind is str or kind is int or value is None or kind is bool:
        return value
    if is_dataclass(value):
        names = _FIELD_NAMES.get(kind)
        if names is None:              # a field marked "omit" is left out while it has that value
            names = _FIELD_NAMES[kind] = tuple((f.name, "omit" in f.metadata, f.metadata.get("omit", _KEEP))
                                               for f in fields(value))
        return {name: to_data(getattr(value, name)) for name, omit, left_out in names
                if not (omit and getattr(value, name) == left_out)}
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
