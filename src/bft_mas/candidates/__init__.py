"""Candidate generation: a batch-wide preflight, then exact enumeration or the bounded search."""

from collections import Counter
from itertools import combinations
from math import comb
from time import perf_counter

from bft_mas.domain import (
    Candidate, CandidateReport, GenerationResult, PlanningSnapshot, committee_size, stable_id,
)
from bft_mas.estimators import ProtocolEstimators
from bft_mas.policies import eligibility_reason


def candidate_id(snapshot_id, task_id, members, mode, f):
    return stable_id((snapshot_id, task_id, members, mode, f))


def _candidate(snapshot_id, task, mode, group, estimate):
    return Candidate(
        candidate_id(snapshot_id, task.task_id, group, mode, task.fault_tolerance),
        task.task_id, group, mode, task.fault_tolerance, estimate.leader, estimate.compute_cost,
        estimate.orchestration_cost, estimate.agreement_cost, estimate.result_cost,
        estimate.communication_cost, estimate.total_cost, estimate.actual_agreement_cost,
        estimate.actual_total_cost, estimate.latency_ms, estimate.quote_references,
    )


def _bounded_pools(snapshot, estimators, pools):
    """Per task: its cheapest committee per mode and leader region, plus a greedy plan's committee."""
    from bft_mas.candidates.bounded import Search

    search = Search(snapshot, estimators.quotes, pools)
    greedy = search.greedy() or {}
    selected = {}
    for task in snapshot.tasks:
        groups = {(mode, members) for mode in task.allowed_modes
                  for _, _, members in search.best_committees(task, mode)}
        if task.task_id in greedy:
            groups.add(greedy[task.task_id])
        selected[task.task_id] = sorted((mode, tuple(sorted(search.ids[i] for i in members)))
                                        for mode, members in groups)
    return selected


def generate(snapshot: PlanningSnapshot) -> GenerationResult:
    start = perf_counter()
    estimators = ProtocolEstimators(snapshot)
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
    search = snapshot.config.search
    exact = search == "exact" or (search == "auto" and total <= limit)
    complete = exact and total <= limit
    status = "COMPLETE" if complete else ("GENERATION_LIMIT" if exact else "BOUNDED")
    bounded = None if exact else _bounded_pools(snapshot, estimators, pools)
    reports = []
    snapshot_id = snapshot.snapshot_id
    for task in snapshot.tasks:
        candidates, groups = [], Counter()
        for mode in sorted(task.allowed_modes) if status != "GENERATION_LIMIT" else ():
            if len(pools[task.task_id, mode]) < committee_size(mode, task.fault_tolerance):
                groups[f"{mode}:INSUFFICIENT_QUALIFIED_AGENTS"] += 1
        if complete:
            for mode in sorted(task.allowed_modes):
                members = pools[task.task_id, mode]
                for group in combinations(members, committee_size(mode, task.fault_tolerance)):
                    # One candidate per group: its cheapest leader that meets the deadline within budget.
                    estimate, reasons = estimators.choose(task, group, mode)
                    if estimate is None:
                        for reason in reasons:
                            groups[f"{mode}:{reason}"] += 1
                        continue
                    candidates.append(_candidate(snapshot_id, task, mode, group, estimate))
        elif bounded is not None:
            for mode, group in bounded[task.task_id]:
                estimate, _ = estimators.choose(task, group, mode)
                if estimate is None:
                    raise RuntimeError(f"bounded search returned an infeasible committee for {task.task_id}")
                candidates.append(_candidate(snapshot_id, task, mode, group, estimate))
        reports.append(CandidateReport(task.task_id, tuple(candidates), tuple(counts[task.task_id]),
                                       tuple(sorted(rejections[task.task_id].items())), tuple(sorted(groups.items()))))
    return GenerationResult(status, tuple(reports), total, limit, complete, (perf_counter() - start) * 1000)
