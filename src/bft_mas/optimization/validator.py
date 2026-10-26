"""Recompute selected assignments from the snapshot, without trusting estimates.

Costs are rebuilt from explicit message lists, not from the estimator's closed forms.
"""

from collections import Counter

from bft_mas.candidates import candidate_id
from bft_mas.domain import (
    PROTOCOLS_AVERAGE, PROTOCOLS_WORST, AssignmentPlan, Candidate, Mode, PlanningSnapshot, ValidationReport,
    committee_size, objective,
)
from bft_mas.estimators.geography import nearest_region
from bft_mas.policies import eligibility_reason, remaining_microseconds

CLIENT, ORCHESTRATOR = object(), object()


def _orchestration_messages(members):
    """Submit, membership notice, then dispatch and completion for every member."""
    messages = [(CLIENT, ORCHESTRATOR), (ORCHESTRATOR, CLIENT)]
    for member in members:
        messages += [(ORCHESTRATOR, member), (member, ORCHESTRATOR)]
    return messages


def _agreement_messages(mode, members, leader):
    """Normal-case consensus messages: single-decree Paxos for CFT, PBFT for BFT."""
    if mode == Mode.DIRECT:
        return []
    followers = [m for m in members if m != leader]
    if mode == Mode.CFT:
        messages = []
        for follower in followers:    # prepare, promise, accept, accepted, decide
            messages += [(leader, follower), (follower, leader), (leader, follower), (follower, leader), (leader, follower)]
        return messages
    messages = [(leader, backup) for backup in followers]                                 # pre-prepare
    messages += [(backup, other) for backup in followers for other in members if other != backup]   # prepare
    messages += [(member, other) for member in members for other in members if other != member]     # commit
    return messages


def _result_messages(mode, members, leader):
    return [(member, CLIENT) for member in members] if mode == Mode.BFT else [(leader, CLIENT)]


def _all_to_all(members):
    return [(a, b) for a in members for b in members if a != b]


def _amendment_messages(members, leader):
    """An amendment round in which every follower rejects: each sends its version to every other member, then the
    leader's ranking requests and the rankings."""
    followers = [m for m in members if m != leader]
    return ([(a, b) for a in followers for b in members if b != a]
            + [(leader, b) for b in followers] + [(b, leader) for b in followers])


def _protocol_messages(mode, members, leader):
    """The protocols' normal case between members: propose, amend, rate's ballot, verdict, store,
    acknowledgement and decided notice per follower; rank, then agree's outputs, rankings, pre-prepare, prepares
    and commits."""
    followers = [m for m in members if m != leader]
    if mode == Mode.CFT:
        return [pair for f in followers for pair in ((leader, f), (f, leader), (leader, f), (f, leader), (leader, f))]
    everyone = [(a, b) for a in members for b in members if a != b]
    return (everyone + [(b, leader) for b in followers] + [(leader, b) for b in followers]
            + [(b, x) for b in followers for x in members if x != b] + everyone)


def _average(snapshot, task, candidate, members, leader, selected_quotes, price, delay, orchestration, processing_ms):
    """`protocols-average-v1` (DEC-102, DEC-103), rebuilt from message lists. Exact cost: every message on its own
    link. Budgeted cost: a message between two followers goes through the leader, the sender paying its leg to the
    leader and the receiver the leg from it; a message to or from the leader is the follower's. Each member's share of
    a rate's extra work is rounded up on its own; the exact extra once in total."""
    quote = {q.agent_id: q for q in selected_quotes}
    followers = [m for m in members if m != leader]
    n = len(members)
    amend, change = ((snapshot.config.amendment_permille, snapshot.config.leader_change_permille) if followers
                     else (0, 0))                 # a single member neither amends nor hands over

    def shares(messages):
        owed = Counter()
        for src, dst in messages:
            if src == leader:
                owed[dst] += price([(leader, dst)])
            elif dst == leader:
                owed[src] += price([(src, leader)])
            else:
                owed[src] += price([(src, leader)])
                owed[dst] += price([(leader, dst)])
        return owed

    def expected(rate, amount):
        return -(-rate * amount // 1000)

    normal = _protocol_messages(candidate.mode, members, leader)
    exact = price(normal)
    if candidate.mode == Mode.CFT:
        compute = quote[leader].compute_cost + sum(quote[m].check_cost for m in followers)
        result = price([(leader, CLIENT)])
        planned = sum(shares(normal).values())
        if amend:
            round_ = _amendment_messages(members, leader)
            owed = shares(round_)
            planned += expected(amend, quote[leader].ranking_cost) + sum(
                expected(amend, owed[m] + quote[m].ranking_cost) for m in followers)
            exact += expected(amend, price(round_) + sum(quote[m].ranking_cost for m in members))
        if change:
            again = [(b, leader) for b in followers] + normal            # takeover requests, one more pass
            owed = shares(again)
            planned += expected(change, quote[leader].compute_cost + result) + sum(
                expected(change, owed[m] + quote[m].check_cost) for m in followers)
            exact += expected(change, price(again) + quote[leader].compute_cost + result
                              + sum(quote[m].check_cost for m in followers))
        radius = max((delay(leader, m) for m in followers), default=0)
        # dispatch to the leader, its run, the ballot and each check and verdict, the store and acknowledgements, the answer
        network_ms = (delay(ORCHESTRATOR, leader) + quote[leader].execution_ms
                      + max((delay(leader, m) + quote[m].check_ms + delay(m, leader) for m in followers), default=0)
                      + 2 * radius + delay(leader, CLIENT))
    else:
        compute = sum(quote[m].compute_cost + quote[m].ranking_cost for m in members)
        result = price(_result_messages(Mode.BFT, members, leader))
        planned = sum(shares(normal).values())
        if change:
            view_change = _all_to_all(members) * 3        # view changes, then the new view's prepares and commits
            owed = shares(view_change)
            planned += sum(expected(change, owed[m]) for m in followers)
            exact += expected(change, price(view_change))
        radius = max((delay(leader, m) for m in followers), default=0)
        pair = 2 * radius                                 # any two members, through the primary
        network_ms = (max(delay(ORCHESTRATOR, m) + quote[m].execution_ms for m in members)
                      + pair                                                      # outputs
                      + max(quote[m].ranking_ms for m in members)                 # rankings
                      + radius + radius                                           # to the primary, pre-prepare
                      + pair + pair                                               # prepares, commits
                      + delay(leader, CLIENT) + radius)                           # replies, through the primary
    total = compute + orchestration + planned + result
    return Candidate(
        candidate_id(snapshot.snapshot_id, task.task_id, members, candidate.mode, task.fault_tolerance),
        task.task_id, members, candidate.mode, task.fault_tolerance, leader, compute, orchestration, planned, result,
        orchestration + planned + result, total, exact, compute + orchestration + exact + result,
        snapshot.config.setup_ms + processing_ms + network_ms,
        tuple((q.task_id, q.agent_id, q.version) for q in selected_quotes),
    )


def validate_plan(plan: AssignmentPlan, snapshot: PlanningSnapshot) -> ValidationReport:
    errors = []
    snapshot_id = snapshot.snapshot_id
    if plan.snapshot_id != snapshot_id:
        errors.append("SNAPSHOT_MISMATCH")
    tasks = {t.task_id: t for t in snapshot.tasks}
    agents = {a.agent_id: a for a in snapshot.agents}
    quotes = {(q.task_id, q.agent_id): q for q in snapshot.quotes}
    links = {}
    for link in snapshot.network.links:
        links[link.region_a, link.region_b] = links[link.region_b, link.region_a] = link
    agreement_ms = {mode: dict(by_f) for mode, by_f in snapshot.config.agreement_ms}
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

        # Regions are derived data: recompute them from coordinates and use only the recomputed values.
        regions = snapshot.network.regions
        located = {CLIENT: nearest_region(task.client_location, regions),
                   ORCHESTRATOR: nearest_region(snapshot.network.orchestrator_location, regions),
                   **{member: nearest_region(agents[member].location, regions) for member in members}}
        if located != {CLIENT: task.client_region, ORCHESTRATOR: snapshot.network.orchestrator_region,
                       **{member: agents[member].region for member in members}}:
            errors.append(f"{prefix}:REGION_MISMATCH")
        region = located.__getitem__
        needed = set(located.values())
        if any((a, b) not in links for a in needed for b in needed):
            errors.append(f"{prefix}:NETWORK_INCOMPLETE")
            continue
        if task.fault_tolerance not in agreement_ms.get(candidate.mode, {}):
            errors.append(f"{prefix}:AGREEMENT_BOUND_MISSING")
            continue

        def price(messages):
            return sum(links[region(src), region(dst)].message_price for src, dst in messages)

        def delay(src, dst):
            return links[region(src), region(dst)].latency_ms

        selected_quotes = [quotes[task.task_id, member] for member in members]
        compute = sum(q.compute_cost for q in selected_quotes)
        orchestration = price(_orchestration_messages(members))
        dispatched = max(delay(ORCHESTRATOR, m) + q.execution_ms for m, q in zip(members, selected_quotes))
        fixed_ms = snapshot.config.setup_ms + agreement_ms[candidate.mode][task.fault_tolerance]
        remaining = remaining_microseconds(task, snapshot)
        options = []    # (planned total, leader, rebuilt candidate) for every leader that qualifies
        any_in_budget = any_in_time = False
        protocols = snapshot.config.cost_model == PROTOCOLS_WORST and candidate.mode != Mode.DIRECT
        average = snapshot.config.cost_model == PROTOCOLS_AVERAGE and candidate.mode != Mode.DIRECT
        for leader in (members[:1] if candidate.mode == Mode.DIRECT else members):
            if average:
                built = _average(snapshot, task, candidate, members, leader, selected_quotes, price, delay,
                                 orchestration, agreement_ms[candidate.mode][task.fault_tolerance])
                any_in_budget |= built.total_cost <= task.budget
                any_in_time |= built.latency_ms * 1000 <= remaining
                if built.total_cost <= task.budget and built.latency_ms * 1000 <= remaining:
                    options.append((built.total_cost, leader, built))
                continue
            actual_agreement = price((_protocol_messages if protocols else _agreement_messages)(
                candidate.mode, members, leader))
            radius = max((delay(leader, m) for m in members if m != leader), default=0)
            if protocols:
                n, f = len(members), task.fault_tolerance
                links_to_leader = price((leader, m) for m in members if m != leader)
                longest = max(q.execution_ms for q in selected_quotes)
                # worst-case compute: f + 1 runs, checks and rankings, priced as runs (DEC-99)
                if candidate.mode == Mode.CFT:
                    worst = (compute * (2 * f + 3) + orchestration + (f + 1) * price([(leader, CLIENT)])
                             + (9 * n + 5 * f - 9 + 2 * f * n) * links_to_leader)
                    view_ms = 3 * longest + 20 * radius
                    network_ms = delay(ORCHESTRATOR, leader) + delay(leader, CLIENT) + 2 * radius + (f + 1) * view_ms
                    normal_compute = compute
                else:
                    normal_compute = 2 * compute
                    worst = (normal_compute + orchestration + price(_result_messages(Mode.BFT, members, leader))
                             + (6 * f + 7) * (n - 1) * links_to_leader)
                    out = delay(ORCHESTRATOR, leader) + radius
                    rankings_due = out + 2 * longest + 3 * radius
                    view_timer = rankings_due + 6 * radius
                    network_ms = (out + longest + 2 * radius + longest
                                  + max(rankings_due + 6 * radius, (2 ** f - 1) * view_timer + 8 * radius)
                                  + delay(leader, CLIENT) + radius)
                result = price(_result_messages(candidate.mode, members, leader))
                agreement = worst - normal_compute - orchestration - result
                total = worst
                communication = orchestration + agreement + result
                latency = snapshot.config.setup_ms + agreement_ms[candidate.mode][task.fault_tolerance] + network_ms
                any_in_budget |= total <= task.budget
                any_in_time |= latency * 1000 <= remaining
                if total <= task.budget and latency * 1000 <= remaining:
                    options.append((total, leader, Candidate(
                        candidate_id(snapshot_id, task.task_id, members, candidate.mode, task.fault_tolerance),
                        task.task_id, members, candidate.mode, task.fault_tolerance, leader, normal_compute,
                        orchestration, agreement, result, communication, total, actual_agreement,
                        normal_compute + orchestration + actual_agreement + result, latency,
                        tuple((q.task_id, q.agent_id, q.version) for q in selected_quotes),
                    )))
                continue
            if candidate.mode == Mode.BFT:
                # planned: the primary-centric upper bound on the all-to-all phases
                agreement = 4 * (len(members) - 1) * price((leader, m) for m in members if m != leader)
                network_ms = 5 * radius + max(delay(m, CLIENT) for m in members)
            else:
                agreement = actual_agreement
                network_ms = (4 * radius if candidate.mode == Mode.CFT else 0) + delay(leader, CLIENT)
            result = price(_result_messages(candidate.mode, members, leader))
            communication = orchestration + agreement + result
            total = compute + communication
            latency = fixed_ms + dispatched + network_ms
            any_in_budget |= total <= task.budget
            any_in_time |= latency * 1000 <= remaining
            if total <= task.budget and latency * 1000 <= remaining:
                options.append((total, leader, Candidate(
                    candidate_id(snapshot_id, task.task_id, members, candidate.mode, task.fault_tolerance),
                    task.task_id, members, candidate.mode, task.fault_tolerance, leader, compute, orchestration,
                    agreement, result, communication, total, actual_agreement,
                    compute + orchestration + actual_agreement + result, latency,
                    tuple((q.task_id, q.agent_id, q.version) for q in selected_quotes),
                )))
        if not options:
            if not any_in_budget:
                errors.append(f"{prefix}:OVER_BUDGET")
            if not any_in_time:
                errors.append(f"{prefix}:DEADLINE_IMPOSSIBLE")
            if any_in_budget and any_in_time:
                errors.append(f"{prefix}:NO_FEASIBLE_LEADER")
            continue
        expected = min(options, key=lambda option: option[:2])[2]    # cheapest leader, ties to the lowest ID
        rebuilt.append(expected)
        if candidate != expected:
            errors.append(f"{prefix}:CANDIDATE_METADATA_MISMATCH")
    for member, used in usage.items():
        if used > agents[member].available_slots:
            errors.append(f"{member}:CAPACITY_EXCEEDED")
    if plan.objective != objective(tuple(rebuilt)):
        errors.append("OBJECTIVE_MISMATCH")
    return ValidationReport(not errors, tuple(errors))
