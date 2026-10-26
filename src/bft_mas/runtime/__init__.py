"""In-memory runtime rules for milestone 2: states, identities, the dispatch gate, slot holds, and
charging (archive/docs/MILESTONE_2_PLAN.md sections 3, 5, 6, and 7). Nothing here is durable.
"""

from collections import Counter
from datetime import datetime
from enum import StrEnum

from bft_mas.domain import Candidate, Mode, PlanningSnapshot, stable_id
from bft_mas.policies import eligibility_reason, remaining_microseconds

SIMULATOR_VERSION = "virtual-time-sim-v1"
AGREEMENT_BACKEND = "central-sim-v1"          # the default backend
RANK_PBFT_BACKEND = "rank-pbft-sim-v1"        # BFT committees run the protocol of DESIGN.md section 9.7
PROTOCOLS_BACKEND = "protocols-sim-v1"        # BFT committees run 9.7, CFT committees 9.8 (DEC-97, DEC-98)
BACKENDS = (AGREEMENT_BACKEND, RANK_PBFT_BACKEND, PROTOCOLS_BACKEND)
CHARGING_POLICY = "fixed-dispatch-v1"
TRANSPORT_MODEL = "link-latency-v1"
EPOCH = 1                    # one attempt per task; membership is frozen


class SimulationInvariantError(RuntimeError):
    """A rule the simulator itself must never break; reported as run status ERROR."""


class TaskState(StrEnum):
    SUBMITTED = "SUBMITTED"
    READY = "READY"
    RESERVED = "RESERVED"
    RUNNING = "RUNNING"         # includes setup
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"


TERMINAL = frozenset({TaskState.SUCCEEDED, TaskState.FAILED, TaskState.EXPIRED, TaskState.CANCELLED})
TRANSITIONS = {
    TaskState.SUBMITTED: {TaskState.READY},
    TaskState.READY: {TaskState.RESERVED, TaskState.EXPIRED},      # EXPIRED only without an attempt
    TaskState.RESERVED: {TaskState.RUNNING},
    TaskState.RUNNING: set(TERMINAL),
}


def transition(current: TaskState, new: TaskState) -> TaskState:
    if new not in TRANSITIONS.get(current, ()):
        raise SimulationInvariantError(f"illegal task transition {current} -> {new}")
    return new


def threshold(mode: Mode, f: int) -> int:
    """Matching distinct-member votes the central collector needs to commit."""
    return {Mode.DIRECT: 1, Mode.CFT: f + 1, Mode.BFT: 2 * f + 1}[mode]


def plan_id(snapshot_id: str, selected: tuple[Candidate, ...]) -> str:
    return stable_id({"snapshot_id": snapshot_id, "candidates": sorted(c.candidate_id for c in selected)})


def run_id(simulation_id: str, plan: str, versions: dict) -> str:
    return stable_id({"simulation_id": simulation_id, "plan_id": plan, "versions": versions})


def attempt_id(run: str, task_id: str) -> str:
    return stable_id({"run_id": run, "task_id": task_id, "attempt": 1, "epoch": EPOCH})


def recheck(snapshot: PlanningSnapshot, selected: tuple[Candidate, ...], now: datetime,
            current: PlanningSnapshot | None = None) -> tuple[str, ...]:
    """Reasons the selected batch cannot be dispatched at `now`; empty if it can.

    `snapshot` is what the plan was made from and `current` the registry at `now` (the same
    snapshot in milestone 2, where versions are static). Candidate and snapshot IDs are not changed.
    """
    current = snapshot if current is None else current
    planned_agents = {a.agent_id: a for a in snapshot.agents}
    planned_tasks = {t.task_id: t for t in snapshot.tasks}
    agents = {a.agent_id: a for a in current.agents}
    tasks = {t.task_id: t for t in current.tasks}
    quotes = {(q.task_id, q.agent_id): q for q in current.quotes}
    reasons = []
    for candidate in sorted(selected, key=lambda c: c.task_id):
        task = tasks.get(candidate.task_id)
        if task is None or task.version != planned_tasks[candidate.task_id].version:
            reasons.append(f"{candidate.task_id}:TASK_VERSION_CHANGED")
            continue
        for task_id, agent_id, version in candidate.quote_references:
            agent, quote = agents.get(agent_id), quotes.get((task_id, agent_id))
            if agent is None or agent.version != planned_agents[agent_id].version:
                reasons.append(f"{task_id}:{agent_id}:AGENT_VERSION_CHANGED")
                continue
            if quote is not None and quote.version != version:
                reasons.append(f"{task_id}:{agent_id}:QUOTE_VERSION_CHANGED")
                continue
            reason = eligibility_reason(agent, task, candidate.mode, current, quote, now)
            if reason:
                reasons.append(f"{task_id}:{agent_id}:{reason}")
        if candidate.latency_ms * 1000 > remaining_microseconds(task, current, now):
            reasons.append(f"{candidate.task_id}:INSUFFICIENT_REMAINING_TIME")
    needed = Counter(member for c in selected for member in c.members)
    for agent_id in sorted(needed):
        if agent_id in agents and needed[agent_id] > agents[agent_id].available_slots:
            reasons.append(f"{agent_id}:INSUFFICIENT_FREE_SLOTS")
    return tuple(reasons)


class SlotLedger:
    """Batch slot holds over the snapshot's `available_slots` (the assignable baseline).

    Capacity above the baseline is occupied externally and is never freed by the simulator.
    """

    def __init__(self, snapshot: PlanningSnapshot):
        self.baseline = {a.agent_id: a.available_slots for a in snapshot.agents}
        self.held = Counter()
        self.holds = {}                  # (task_id, member) -> time the hold was placed (µs)
        self.released = {}               # (task_id, member) -> (time, reason)
        self.slot_microseconds = 0

    def reserve(self, selected: tuple[Candidate, ...], now: int) -> bool:
        """Hold one slot per selected task and member, all or none."""
        needed = Counter(member for c in selected for member in c.members)
        if any(self.held[a] + n > self.baseline.get(a, 0) for a, n in needed.items()):
            return False
        for candidate in selected:
            for member in candidate.members:
                self.holds[candidate.task_id, member] = now
                self.held[member] += 1
        return True

    def release(self, task_id: str, member: str, now: int, reason: str) -> bool:
        start = self.holds.pop((task_id, member), None)
        if start is None:
            return False
        self.held[member] -= 1
        if self.held[member] < 0:
            raise SimulationInvariantError(f"negative hold count for {member}")
        self.slot_microseconds += now - start
        self.released[task_id, member] = (now, reason)
        return True

    def task_held(self, task_id: str) -> bool:
        return any(key[0] == task_id for key in self.holds)


def charge(selected: tuple[Candidate, ...], budgets: dict[str, int]) -> dict[str, dict]:
    """`fixed-dispatch-v1`: at the dispatch gate reserve the planned cost and incur the exact
    normal-case cost, in one operation, so nothing stays reserved. Never refunded or repeated."""
    charges = {}
    for c in selected:
        if not c.actual_total_cost <= c.total_cost <= budgets[c.task_id]:
            raise SimulationInvariantError(f"{c.task_id}: charged <= planned <= budget does not hold")
        charges[c.task_id] = {"budget": budgets[c.task_id], "planned_cost": c.total_cost,
                              "charged_cost": c.actual_total_cost}
    return charges
