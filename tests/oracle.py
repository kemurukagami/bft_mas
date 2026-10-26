"""Independent reference implementation for tests.

Costs come from explicit message lists and plans from exhaustive search. It reads only
snapshot records: it never calls the production estimators, candidate generator, or
validator, so agreement with them is evidence rather than a tautology.
"""

from collections import Counter
from datetime import timedelta
from itertools import combinations, product

from bft_mas.domain import Mode

SIZE = {Mode.DIRECT: lambda f: 1, Mode.CFT: lambda f: 2 * f + 1, Mode.BFT: lambda f: 3 * f + 1}


def tables(snapshot):
    price, latency = {}, {}
    for link in snapshot.network.links:
        for pair in ((link.region_a, link.region_b), (link.region_b, link.region_a)):
            price[pair], latency[pair] = link.message_price, link.latency_ms
    return price, latency


def messages(mode, members, leader):
    """(phase, source, destination) for every message of the normal case."""
    out = [("orchestration", "client", "orchestrator"), ("orchestration", "orchestrator", "client")]
    for member in members:
        out += [("orchestration", "orchestrator", member), ("orchestration", member, "orchestrator")]
    followers = [m for m in members if m != leader]
    if mode == Mode.CFT:
        for follower in followers:
            out += [("agreement", leader, follower), ("agreement", follower, leader)] * 2    # two round trips
            out.append(("agreement", leader, follower))                                       # decide
    if mode == Mode.BFT:
        out += [("agreement", leader, backup) for backup in followers]                                    # pre-prepare
        out += [("agreement", backup, other) for backup in followers for other in members if other != backup]
        out += [("agreement", member, other) for member in members for other in members if other != member]
        out += [("result", member, "client") for member in members]
    else:
        out.append(("result", leader, "client"))
    return out


def protocol_messages(mode, members, leader):
    """(phase, source, destination) of the chosen protocols' normal case (DESIGN 9.8, 9.7)."""
    out = [("orchestration", "client", "orchestrator"), ("orchestration", "orchestrator", "client")]
    for member in members:
        out += [("orchestration", "orchestrator", member), ("orchestration", member, "orchestrator")]
    followers = [m for m in members if m != leader]
    if mode == Mode.CFT:
        for follower in followers:
            for kind in ("ballot", "verdict", "store", "ack", "decided"):
                src, dst = (follower, leader) if kind in ("verdict", "ack") else (leader, follower)
                out.append(("agreement", src, dst))
        out.append(("result", leader, "client"))
        return out
    for a in members:                                   # outputs, every member to every other
        out += [("agreement", a, b) for b in members if b != a]
    out += [("agreement", b, leader) for b in followers]       # rankings to the primary
    out += [("agreement", leader, b) for b in followers]       # pre-prepare
    for b in followers:                                 # prepares
        out += [("agreement", b, x) for x in members if x != b]
    for a in members:                                   # commits
        out += [("agreement", a, b) for b in members if b != a]
    out += [("result", m, "client") for m in members]
    return out


def protocol_committee(snapshot, task, mode, members, leader):
    """`protocols-worst-v1` (DEC-99): the normal case exactly, from message lists; the planned worst case from DESIGN
    9.8 and 9.7, with checks and rankings priced as runs and the latency bound of DEC-99."""
    price, latency = tables(snapshot)
    agent_region = {a.agent_id: a.region for a in snapshot.agents}
    quotes = {(q.task_id, q.agent_id): q for q in snapshot.quotes}

    def region(endpoint):
        return {"client": task.client_region, "orchestrator": snapshot.network.orchestrator_region}.get(
            endpoint) or agent_region[endpoint]

    phase = Counter()
    for name, src, dst in protocol_messages(mode, members, leader):
        phase[name] += price[region(src), region(dst)]
    n, f = len(members), task.fault_tolerance
    w = {m: quotes[task.task_id, m].compute_cost for m in members}
    e = {m: quotes[task.task_id, m].execution_ms for m in members}
    h = sum(price[region(leader), region(m)] for m in members if m != leader)
    r = max((latency[region(leader), region(m)] for m in members if m != leader), default=0)
    lo, lc, big_e = latency[region("orchestrator"), region(leader)], latency[region(leader), region("client")], max(e.values())
    processing = dict(dict(snapshot.config.agreement_ms)[mode])[f]
    if mode == Mode.CFT:
        compute = w[leader] + sum(w[m] for m in members if m != leader)       # a run, then checks
        a = 7 * n + 7 * f - 7 + 2 * (f + 1) * (n - 1)
        total = (sum(w[m] + (f + 1) * (w[m] + w[m]) + 2 * price[region("orchestrator"), region(m)] for m in members)
                 + 2 * price[region("client"), region("orchestrator")] + (f + 1) * price[region(leader), region("client")]
                 + a * h)
        d = 2 * r
        view = (big_e + 2 * d) + (big_e + 2 * d) + (big_e + 2 * d) + 2 * d + 2 * d
        network = (lo + r) + (f + 1) * view + (lc + r)
    else:
        compute = sum(w[m] + w[m] for m in members)                          # a run and a ranking each
        total = (compute + phase["orchestration"] + phase["result"] + (7 + 6 * f) * (n - 1) * h)
        d, lp = 2 * r, r
        out_wait = big_e + d
        rank_wait = (lo + r) + big_e + d + big_e + lp
        theta = rank_wait + 2 * lp + 2 * d
        network = (lo + r) + max(out_wait, big_e + d) + big_e + max(rank_wait + 2 * lp + 2 * d,
                                                                   theta * (2 ** f - 1) + 4 * d) + (lc + r)
    agreement = total - compute - phase["orchestration"] - phase["result"]
    return dict(compute=compute, orchestration=phase["orchestration"], agreement=agreement, result=phase["result"],
                actual_agreement=phase["agreement"], total=total,
                actual_total=compute + phase["orchestration"] + phase["agreement"] + phase["result"],
                latency=snapshot.config.setup_ms + network + processing)


def average_committee(snapshot, task, mode, members, leader):
    """`protocols-average-v1` (DEC-102, DEC-103): the protocols' fault-free path, plus the expected extra work at the
    configured rates (per mille). Exact: each message on its own link, the extra rounded up once. Budgeted: a message
    between two followers is two legs through the leader, each charged to the follower at its end, and each member's
    expected extra is rounded up on its own."""
    price, latency = tables(snapshot)
    where = {a.agent_id: a.region for a in snapshot.agents}
    where.update(client=task.client_region, orchestrator=snapshot.network.orchestrator_region)
    q = {m: next(x for x in snapshot.quotes if x.task_id == task.task_id and x.agent_id == m) for m in members}
    followers = [m for m in members if m != leader]
    n = len(members)
    cfg = snapshot.config

    def cost(src, dst):
        return price[where[src], where[dst]]

    def ceil_per_mille(rate, amount):
        whole, rest = divmod(rate * amount, 1000)
        return whole + (rest > 0)

    def legs(pairs):
        """Each follower's budgeted share of a list of member-to-member messages."""
        owed = {m: 0 for m in followers}
        for src, dst in pairs:
            for end in (src, dst):
                if end != leader:
                    owed[end] += cost(end, leader)
        return owed

    orchestration = 2 * cost("client", "orchestrator") + sum(cost("orchestrator", m) + cost(m, "orchestrator")
                                                             for m in members)
    everyone = [(a, b) for a in members for b in members if a != b]
    if mode == Mode.CFT:
        between = []
        for b in followers:                       # ballot, verdict, store, acknowledgement, decided notice
            between += [(leader, b), (b, leader), (leader, b), (b, leader), (leader, b)]
        compute = q[leader].compute_cost + sum(q[b].check_cost for b in followers)
        result = cost(leader, "client")
        exact = sum(cost(a, b) for a, b in between)
        planned = sum(legs(between).values())
        if cfg.amendment_permille and followers:
            rate = cfg.amendment_permille
            amendment = ([(a, b) for a in followers for b in members if b != a]
                         + [(leader, b) for b in followers] + [(b, leader) for b in followers])
            owed = legs(amendment)
            planned += ceil_per_mille(rate, q[leader].ranking_cost)
            planned += sum(ceil_per_mille(rate, owed[b] + q[b].ranking_cost) for b in followers)
            exact += ceil_per_mille(rate, sum(cost(a, b) for a, b in amendment) + sum(q[m].ranking_cost for m in members))
        if cfg.leader_change_permille and followers:
            rate = cfg.leader_change_permille
            again = [(b, leader) for b in followers] + between
            owed = legs(again)
            planned += ceil_per_mille(rate, q[leader].compute_cost + result)
            planned += sum(ceil_per_mille(rate, owed[b] + q[b].check_cost) for b in followers)
            exact += ceil_per_mille(rate, sum(cost(a, b) for a, b in again) + q[leader].compute_cost + result
                                    + sum(q[b].check_cost for b in followers))
        hop = {b: latency[where[leader], where[b]] for b in followers}
        radius = max(hop.values(), default=0)
        steps = [latency[where["orchestrator"], where[leader]], q[leader].execution_ms,
                 max((hop[b] + q[b].check_ms + hop[b] for b in followers), default=0), radius, radius,
                 latency[where[leader], where["client"]]]
    else:
        between = (everyone + [(b, leader) for b in followers] + [(leader, b) for b in followers]
                   + [(b, x) for b in followers for x in members if x != b] + everyone)
        compute = sum(q[m].compute_cost + q[m].ranking_cost for m in members)
        result = sum(cost(m, "client") for m in members)
        exact = sum(cost(a, b) for a, b in between)
        planned = sum(legs(between).values())
        if cfg.leader_change_permille and followers:
            rate = cfg.leader_change_permille
            owed = legs(everyone * 3)
            planned += sum(ceil_per_mille(rate, owed[b]) for b in followers)
            exact += ceil_per_mille(rate, 3 * sum(cost(a, b) for a, b in everyone))
        radius = max((latency[where[leader], where[b]] for b in followers), default=0)
        steps = [max(latency[where["orchestrator"], where[m]] + q[m].execution_ms for m in members),
                 2 * radius, max(q[m].ranking_ms for m in members), radius, radius, 2 * radius, 2 * radius,
                 latency[where[leader], where["client"]] + radius]
    processing = dict(dict(cfg.agreement_ms)[mode])[task.fault_tolerance]
    return dict(compute=compute, orchestration=orchestration, agreement=planned, result=result, actual_agreement=exact,
                total=compute + orchestration + planned + result, actual_total=compute + orchestration + exact + result,
                latency=cfg.setup_ms + sum(steps) + processing)


def committee(snapshot, task, mode, members, leader):
    """Cost phases, actual cost, and latency of one committee with a designated leader."""
    if snapshot.config.cost_model == "protocols-average-v1" and mode != Mode.DIRECT:
        return average_committee(snapshot, task, mode, members, leader)
    if snapshot.config.cost_model == "protocols-worst-v1" and mode != Mode.DIRECT:
        return protocol_committee(snapshot, task, mode, members, leader)
    price, latency = tables(snapshot)
    agent_region = {a.agent_id: a.region for a in snapshot.agents}
    quotes = {(q.task_id, q.agent_id): q for q in snapshot.quotes}

    def region(endpoint):
        return {"client": task.client_region, "orchestrator": snapshot.network.orchestrator_region}.get(
            endpoint) or agent_region[endpoint]

    phase = Counter()
    for name, src, dst in messages(mode, members, leader):
        phase[name] += price[region(src), region(dst)]
    compute = sum(quotes[task.task_id, m].compute_cost for m in members)
    actual_agreement = phase["agreement"]
    if mode == Mode.BFT:        # planned: upper bound through the primary
        planned_agreement = 4 * (len(members) - 1) * sum(price[region(leader), region(m)] for m in members if m != leader)
    else:
        planned_agreement = actual_agreement
    dispatched = max(latency[region("orchestrator"), region(m)] + quotes[task.task_id, m].execution_ms for m in members)
    radius = max((latency[region(leader), region(m)] for m in members if m != leader), default=0)
    if mode == Mode.DIRECT:
        network = latency[region(leader), region("client")]
    elif mode == Mode.CFT:
        network = 4 * radius + latency[region(leader), region("client")]
    else:
        network = 5 * radius + max(latency[region(m), region("client")] for m in members)
    processing = dict(dict(snapshot.config.agreement_ms)[mode])[task.fault_tolerance]
    return dict(
        compute=compute, orchestration=phase["orchestration"], agreement=planned_agreement, result=phase["result"],
        actual_agreement=actual_agreement,
        total=compute + phase["orchestration"] + planned_agreement + phase["result"],
        actual_total=compute + phase["orchestration"] + actual_agreement + phase["result"],
        latency=snapshot.config.setup_ms + dispatched + network + processing,
    )


def options(snapshot, task):
    """Every feasible (mode, members, planned cost), in candidate order: by mode, then members.
    The cost is that of the cheapest leader meeting the deadline within budget."""
    remaining = (task.deadline_at - snapshot.planning_time) // timedelta(microseconds=1)
    quoted = {q.agent_id for q in snapshot.quotes if q.task_id == task.task_id}
    found = []
    for mode in task.allowed_modes:
        eligible = [a.agent_id for a in snapshot.agents
                    if task.required_skills <= a.skills and mode in a.modes and a.agent_id in quoted]
        for members in combinations(sorted(eligible), SIZE[mode](task.fault_tolerance)):
            costs = []
            for leader in (members[:1] if mode == Mode.DIRECT else members):
                c = committee(snapshot, task, mode, members, leader)
                if c["latency"] * 1000 <= remaining and c["total"] <= task.budget:
                    costs.append(c["total"])
            if costs:
                found.append((mode, members, min(costs)))
    return sorted(found)


def _best(snapshot):
    """(minimum planned cost, per-task option indices of the lexicographically first optimal plan)."""
    choices = [options(snapshot, task) for task in snapshot.tasks]
    capacity = {a.agent_id: a.available_slots for a in snapshot.agents}
    best = None
    for picks in product(*(range(len(c)) for c in choices)):
        assignment = [choices[t][i] for t, i in enumerate(picks)]
        usage = Counter(a for _, members, _ in assignment for a in members)
        if any(count > capacity[a] for a, count in usage.items()):
            continue
        key = (sum(cost for _, _, cost in assignment), picks)
        best = key if best is None else min(best, key)
    return best, choices


def exhaustive_plan_cost(snapshot):
    """Minimum planned cost over every assignment within capacity, or None when there is none."""
    best, _ = _best(snapshot)
    return None if best is None else best[0]


def lexicographic_optimum(snapshot):
    """{task_id: (mode, members)} of the optimal plan that is first in task order and candidate order."""
    best, choices = _best(snapshot)
    if best is None:
        return None
    return {task.task_id: choices[t][i][:2] for t, (task, i) in enumerate(zip(snapshot.tasks, best[1]))}
