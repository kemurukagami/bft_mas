"""Recompute selected assignments from the snapshot, without trusting estimates."""

from collections import Counter
from itertools import combinations

from bft_mas.candidates import candidate_id
from bft_mas.domain import (
    AssignmentPlan, Candidate, PlanningSnapshot, ValidationReport, committee_size, objective,
)
from bft_mas.policies import eligibility_reason, remaining_microseconds
from bft_mas.estimators.geography import distance_meters


def validate_plan(plan: AssignmentPlan, snapshot: PlanningSnapshot) -> ValidationReport:
    errors = []
    snapshot_id = snapshot.snapshot_id
    if plan.snapshot_id != snapshot_id:
        errors.append("SNAPSHOT_MISMATCH")
    tasks = {t.task_id: t for t in snapshot.tasks}
    agents = {a.agent_id: a for a in snapshot.agents}
    quotes = {(q.task_id, q.agent_id): q for q in snapshot.quotes}
    distances = {(d.agent_a, d.agent_b): d.value for d in snapshot.distances}
    coverage = Counter(c.task_id for c in plan.selected)
    if coverage != Counter({task_id: 1 for task_id in tasks}):
        errors.append("EXACT_ONE_VIOLATION")
    usage, rebuilt = Counter(), []
    for candidate in plan.selected:
        prefix = candidate.task_id
        task = tasks.get(candidate.task_id)
        if task is None:
            errors.append(f"{prefix}:UNKNOWN_TASK")
            continue
        if candidate.mode not in task.allowed_modes or candidate.f != task.fault_tolerance:
            errors.append(f"{prefix}:INVALID_MODE_OR_F")
            continue
        members = candidate.members
        if (len(members) != committee_size(candidate.mode, task.fault_tolerance)
                or members != tuple(sorted(set(members)))):
            errors.append(f"{prefix}:INVALID_MEMBERSHIP")
            continue
        invalid = False
        for member in members:
            if member not in agents:
                errors.append(f"{prefix}:UNKNOWN_AGENT:{member}")
                invalid = True
                continue
            reason = eligibility_reason(agents[member], task, candidate.mode, snapshot, quotes.get((task.task_id, member)))
            if reason:
                errors.append(f"{prefix}:{member}:{reason}")
                invalid = True
            usage[member] += 1
        if invalid:
            continue
        pairs = [tuple(sorted(pair)) for pair in combinations(members, 2)]
        if any(pair not in distances for pair in pairs):
            errors.append(f"{prefix}:UNKNOWN_TOPOLOGY")
            continue
        selected_quotes = [quotes[task.task_id, member] for member in members]
        compute = sum(q.compute_cost for q in selected_quotes)
        communication = sum(dict(q.communication_costs).get(candidate.mode, 0) for q in selected_quotes)
        cost = compute + communication
        measured = [distance_meters(agents[a].location, agents[b].location) for a, b in pairs]
        if any(distances[pair] != value for pair, value in zip(pairs, measured)):
            errors.append(f"{prefix}:DISTANCE_METADATA_MISMATCH")
        diameter = max(measured, default=0)
        latency = snapshot.config.setup_ms + max(q.execution_ms for q in selected_quotes) + dict(snapshot.config.agreement_ms)[candidate.mode]
        if cost > task.budget:
            errors.append(f"{prefix}:OVER_BUDGET")
        if latency * 1000 > remaining_microseconds(task, snapshot):
            errors.append(f"{prefix}:DEADLINE_IMPOSSIBLE")
        expected = Candidate(
            candidate_id(snapshot_id, task.task_id, members, candidate.mode, task.fault_tolerance),
            task.task_id, members, candidate.mode, task.fault_tolerance, compute, communication, cost,
            diameter, latency, tuple((q.task_id, q.agent_id, q.version) for q in selected_quotes),
            snapshot.config.lambda_denominator * cost + snapshot.config.lambda_numerator * diameter,
        )
        rebuilt.append(expected)
        if candidate != expected:
            errors.append(f"{prefix}:CANDIDATE_METADATA_MISMATCH")
    for member, used in usage.items():
        if used > agents[member].available_slots:
            errors.append(f"{member}:CAPACITY_EXCEEDED")
    if plan.objective != objective(tuple(rebuilt), snapshot.config):
        errors.append("OBJECTIVE_MISMATCH")
    return ValidationReport(not errors, tuple(errors))
