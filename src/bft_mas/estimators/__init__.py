"""Protocol cost and latency estimates from the region tables (DESIGN.md section 2).

Costs count the messages of the normal case: no leader failure, view change, or retransmission.
CFT committees run single-decree Paxos; BFT committees run PBFT.
"""

from dataclasses import dataclass

from bft_mas.domain import Mode, PlanningSnapshot, TaskSpec
from bft_mas.policies import remaining_microseconds

PAXOS_MESSAGES_PER_FOLLOWER = 5      # prepare, promise, accept, accepted, decide
PAXOS_HOPS = 4                       # two round trips between the leader and its followers
PBFT_HOPS = 5                        # pre-prepare, then prepare and commit, each at most two leader hops


@dataclass(frozen=True)
class Estimate:
    leader: str
    compute_cost: int
    orchestration_cost: int
    agreement_cost: int
    result_cost: int
    actual_agreement_cost: int
    latency_ms: int
    quote_references: tuple[tuple[str, str, int], ...]

    @property
    def communication_cost(self) -> int:
        return self.orchestration_cost + self.agreement_cost + self.result_cost

    @property
    def total_cost(self) -> int:
        return self.compute_cost + self.communication_cost

    @property
    def actual_total_cost(self) -> int:
        return self.compute_cost + self.orchestration_cost + self.actual_agreement_cost + self.result_cost


class ProtocolEstimators:
    version = "protocol-v1"

    def __init__(self, snapshot: PlanningSnapshot):
        self.snapshot = snapshot
        self.config = snapshot.config
        self.quotes = {(q.task_id, q.agent_id): q for q in snapshot.quotes}
        self.region = {a.agent_id: a.region for a in snapshot.agents}
        self.orchestrator = snapshot.network.orchestrator_region
        self.price, self.latency = {}, {}
        for link in snapshot.network.links:
            for pair in ((link.region_a, link.region_b), (link.region_b, link.region_a)):
                self.price[pair] = link.message_price
                self.latency[pair] = link.latency_ms
        self.agreement = {mode: dict(by_f) for mode, by_f in self.config.agreement_ms}

    def estimate(self, task: TaskSpec, members: tuple[str, ...], mode: Mode, leader: str) -> Estimate:
        """Cost and latency of one committee with a designated leader (Paxos) or primary (PBFT)."""
        price, latency, region = self.price, self.latency, self.region
        o, c, lead = self.orchestrator, task.client_region, region[leader]
        quotes = [self.quotes[task.task_id, member] for member in members]
        followers = [region[m] for m in members if m != leader]
        # submit and membership notice, then dispatch and completion for every member
        orchestration = 2 * price[c, o] + sum(2 * price[o, region[m]] for m in members)
        dispatched = max(latency[o, region[m]] + q.execution_ms for m, q in zip(members, quotes))
        radius = max((latency[lead, r] for r in followers), default=0)
        if mode == Mode.DIRECT:
            agreement = actual = 0
            result = price[lead, c]
            network_ms = latency[lead, c]
        elif mode == Mode.CFT:
            agreement = actual = PAXOS_MESSAGES_PER_FOLLOWER * sum(price[lead, r] for r in followers)
            result = price[lead, c]
            network_ms = PAXOS_HOPS * radius + latency[lead, c]
        else:
            # Planned: primary-centric upper bound 4(n-1)H. Actual: 4 times the sum over member pairs.
            agreement = 4 * (len(members) - 1) * sum(price[lead, r] for r in followers)
            regions = [region[m] for m in members]
            actual = 4 * sum(price[a, b] for i, a in enumerate(regions) for b in regions[i + 1:])
            result = sum(price[r, c] for r in regions)
            network_ms = PBFT_HOPS * radius + max(latency[r, c] for r in regions)
        return Estimate(
            leader, sum(q.compute_cost for q in quotes), orchestration, agreement, result, actual,
            self.config.setup_ms + dispatched + network_ms + self.agreement[mode][task.fault_tolerance],
            tuple((q.task_id, q.agent_id, q.version) for q in quotes),
        )

    def choose(self, task: TaskSpec, members: tuple[str, ...], mode: Mode) -> tuple[Estimate | None, tuple[str, ...]]:
        """Cheapest leader that meets the deadline within budget (ties: lowest agent ID).

        Returns the estimate, or None with the reasons no leader qualifies.
        """
        remaining = remaining_microseconds(task, self.snapshot)
        leaders = members[:1] if mode == Mode.DIRECT else members
        estimates = [self.estimate(task, members, mode, leader) for leader in leaders]
        feasible = [e for e in estimates if e.latency_ms * 1000 <= remaining and e.total_cost <= task.budget]
        if feasible:
            return min(feasible, key=lambda e: (e.total_cost, e.leader)), ()
        reasons = []
        if all(e.total_cost > task.budget for e in estimates):
            reasons.append("OVER_BUDGET")
        if all(e.latency_ms * 1000 > remaining for e in estimates):
            reasons.append("DEADLINE_IMPOSSIBLE")
        return None, tuple(reasons) or ("NO_FEASIBLE_LEADER",)
