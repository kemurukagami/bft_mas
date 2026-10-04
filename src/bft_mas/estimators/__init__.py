"""Fixed scenario estimators. Distances never substitute for transport time."""

from dataclasses import dataclass
from itertools import combinations

from bft_mas.domain import Mode, PlanningSnapshot


@dataclass(frozen=True)
class Estimate:
    compute_cost: int
    communication_cost: int
    diameter: int
    latency_ms: int
    quote_references: tuple[tuple[str, str, int], ...]


class FixedEstimators:
    version = "fixed-v1"

    def __init__(self, snapshot: PlanningSnapshot):
        self.config = snapshot.config
        self.quotes = {(q.task_id, q.agent_id): q for q in snapshot.quotes}
        self.distances = {(d.agent_a, d.agent_b): d.value for d in snapshot.distances}

    def estimate(self, task_id: str, members: tuple[str, ...], mode: Mode) -> Estimate | None:
        pair_distances = []
        for pair in combinations(members, 2):
            distance = self.distances.get(tuple(sorted(pair)))
            if distance is None:
                return None
            pair_distances.append(distance)
        quotes = [self.quotes[task_id, member] for member in members]
        communication = sum(dict(q.communication_costs).get(mode, 0) for q in quotes)
        return Estimate(
            sum(q.compute_cost for q in quotes), communication, max(pair_distances, default=0),
            self.config.setup_ms + max(q.execution_ms for q in quotes) + dict(self.config.agreement_ms)[mode],
            tuple((q.task_id, q.agent_id, q.version) for q in quotes),
        )
