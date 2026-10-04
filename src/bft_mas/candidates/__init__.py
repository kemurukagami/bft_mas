"""Exact candidate enumeration with a batch-wide preflight cap."""

from collections import Counter
from itertools import combinations
from math import comb
from time import perf_counter

from bft_mas.domain import (
    Candidate, CandidateReport, GenerationResult, PlanningSnapshot, committee_size, stable_id,
)
from bft_mas.estimators import FixedEstimators
from bft_mas.policies import eligibility_reason, remaining_microseconds


def candidate_id(snapshot_id, task_id, members, mode, f):
    return stable_id((snapshot_id, task_id, members, mode, f))


def generate(snapshot: PlanningSnapshot) -> GenerationResult:
    start = perf_counter()
    estimators = FixedEstimators(snapshot)
    pools, counts, rejections = {}, {}, {}
    total = 0
    # Complete preflight before constructing even the first candidate.
    for task in snapshot.tasks:
        counts[task.task_id], rejections[task.task_id] = [], Counter()
        for mode in sorted(task.allowed_modes):
            eligible = []
            for agent in snapshot.agents:
                reason = eligibility_reason(agent, task, mode, snapshot, estimators.quotes.get((task.task_id, agent.agent_id)))
                if reason:
                    rejections[task.task_id][f"{mode}:{reason}"] += 1
                else:
                    eligible.append(agent.agent_id)
            size = committee_size(mode, task.fault_tolerance)
            count = comb(len(eligible), size) if size <= len(eligible) else 0
            pools[task.task_id, mode] = tuple(eligible)
            counts[task.task_id].append((mode, count))
            total += count
    limit = snapshot.config.generation_limit
    complete = total <= limit
    reports = []
    snapshot_id = snapshot.snapshot_id
    for task in snapshot.tasks:
        candidates, groups = [], Counter()
        if complete:
            for mode in sorted(task.allowed_modes):
                members = pools[task.task_id, mode]
                size = committee_size(mode, task.fault_tolerance)
                if len(members) < size:
                    groups[f"{mode}:INSUFFICIENT_QUALIFIED_AGENTS"] += 1
                    continue
                for group in combinations(members, size):
                    estimate = estimators.estimate(task.task_id, group, mode)
                    if estimate is None:
                        groups[f"{mode}:UNKNOWN_TOPOLOGY"] += 1
                        continue
                    cost = estimate.compute_cost + estimate.communication_cost
                    reasons = []
                    if cost > task.budget:
                        reasons.append("OVER_BUDGET")
                    if estimate.latency_ms * 1000 > remaining_microseconds(task, snapshot):
                        reasons.append("DEADLINE_IMPOSSIBLE")
                    if reasons:
                        for reason in reasons:
                            groups[f"{mode}:{reason}"] += 1
                        continue
                    candidates.append(Candidate(
                        candidate_id(snapshot_id, task.task_id, group, mode, task.fault_tolerance),
                        task.task_id, group, mode, task.fault_tolerance, estimate.compute_cost,
                        estimate.communication_cost, cost, estimate.diameter, estimate.latency_ms,
                        estimate.quote_references,
                        snapshot.config.lambda_denominator * cost + snapshot.config.lambda_numerator * estimate.diameter,
                    ))
        reports.append(CandidateReport(task.task_id, tuple(candidates), tuple(counts[task.task_id]),
                                       tuple(sorted(rejections[task.task_id].items())), tuple(sorted(groups.items()))))
    return GenerationResult("COMPLETE" if complete else "GENERATION_LIMIT", tuple(reports), total, limit,
                            complete, (perf_counter() - start) * 1000)
