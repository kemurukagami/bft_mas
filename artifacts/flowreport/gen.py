"""Edge-case batches for comparing flow with the ILP planner (throwaway, not recorded).

Every batch starts from E2's generator (prototypes/paper_experiments/gen_hubs.py: agents around 20 real
cities, E1's ten models, quotes from the catalog, regions at 150 km, slots 2-3 free) and changes one
thing, the family's knob. The build draws the same random stream at every level of a family (the knobs
are drawn or applied after it), so levels differ only in the knob.

family     level                    what changes
deadline   k                        every deadline = the category's P90 time on the 8B profile x k (E2: 1.0-2.0)
budget     b (None: no budget)      every budget = b x the cheapest committee that serves the task alone
modes      q                        every f >= 1 task allows CFT or BFT, every f = 0 task any mode; a share q
                                    of the agents supports CFT (all support direct and BFT)
capacity   rho                      free slots spread at random so that members needed / free slots = rho
messages   m                        every message price x m (0: messages are free)
fault      f                        every task BFT at this f; as many tasks as fill about 70% of the slots
skills     p                        each task needs one of 5 skills; each agent holds each with probability p
geography  one/two/even/uneven      agents, clients and orchestrator around 1 city, 2 far cities, 20 cities
                                    dealt evenly, or 20 cities with Zipf weights (E2)
ties       r (0-4)                  every node of a model quotes the same price (no 0.5-1.5 factor), agents
                                    around one city; level r relabels the agents by permutation r
Tiers: S = 16 agents, 8 tasks (small enough to enumerate: the exact planner gives the optimum);
       M = 200 agents, 100 tasks (E2's size); L = 1,000 agents, 500 tasks.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "prototypes/paper_experiments"))   # DEC-102
import gen_hubs                                                              # noqa: E402

from bft_mas.candidates.bounded import Search                                # noqa: E402
from bft_mas.domain import Mode, committee_size                              # noqa: E402
from bft_mas.estimators import ProtocolEstimators                            # noqa: E402
from bft_mas.interfaces.scenario import parse_scenario                       # noqa: E402
from bft_mas.policies import eligibility_reason                              # noqa: E402

TIERS = {"S": (16, 0.5), "M": (200, 0.5), "L": (1000, 0.5)}
FAMILIES = {
    "deadline": [1.0, 1.05, 1.1, 1.15, 1.2, 1.3, 1.5, 2.0, 3.0],
    "budget": [1.0, 1.5, 2.0, 3.0, 5.0, 8.0, None],
    "modes": [1.0, 0.5, 0.25],
    "capacity": [0.5, 0.8, 0.9, 0.95, 1.0, 1.05],
    "messages": [0, 1, 10, 100, 1000],
    "fault": [1, 2, 3],
    "skills": [1.0, 0.6, 0.4, 0.3],
    "geography": ["one", "two", "even", "uneven"],
    "ties": [0, 1, 2, 3, 4],
}
AGREEMENT = {"direct": {"0": 0}, "cft": {"0": 20, "1": 50, "2": 70, "3": 90},
             "bft": {"0": 40, "1": 100, "2": 150, "3": 200}}
CITY = {name: (name, lat, lon) for name, lat, lon in gen_hubs.CITIES}
KIND_SIZE = {("direct", 0): 1, ("cft", 1): 3, ("bft", 1): 4, ("cft", 2): 5, ("bft", 2): 7}


def _build(agents, share, distribution, seed, slots, deadline=None, kinds=None, price=None, cities=None, allow=None):
    saved = gen_hubs.DEADLINE_FACTOR, gen_hubs.KINDS, gen_hubs.PRICE_FACTOR, gen_hubs.CITIES
    try:
        if deadline is not None:
            gen_hubs.DEADLINE_FACTOR = (deadline, deadline)
        if kinds is not None:
            gen_hubs.KINDS = kinds
        if price is not None:
            gen_hubs.PRICE_FACTOR = price
        if cities is not None:
            gen_hubs.CITIES = cities
        data = gen_hubs.build(agents, share, distribution, seed, slots, allow=allow)
        data["config"]["agreement_ms"] = AGREEMENT
        network = gen_hubs.derive_network(data, 150)
    finally:
        gen_hubs.DEADLINE_FACTOR, gen_hubs.KINDS, gen_hubs.PRICE_FACTOR, gen_hubs.CITIES = saved
    return dict(data, network=network)


def cheapest_alone(data):
    """{task_id: the cheapest committee cost that serves the task alone (any allowed mode), or None}."""
    snap = parse_scenario(data)
    est = ProtocolEstimators(snap)
    pools = {(t.task_id, m): tuple(a.agent_id for a in snap.agents
                                   if eligibility_reason(a, t, m, snap, est.quotes.get((t.task_id, a.agent_id))) is None)
             for t in snap.tasks for m in t.allowed_modes}
    search = Search(snap, est.quotes, pools)
    out = {}
    for t in snap.tasks:
        costs = [c for m in t.allowed_modes for c, _, _ in search.best_committees(t, m, best_only=True)]
        out[t.task_id] = min(costs) if costs else None
    return out


def relabel(data, rng):
    ids = [a["agent_id"] for a in data["agents"]]
    perm = ids[:]
    rng.shuffle(perm)
    new = dict(zip(ids, perm))
    return dict(data, agents=[dict(a, agent_id=new[a["agent_id"]]) for a in data["agents"]],
                quotes=[dict(q, agent_id=new[q["agent_id"]]) for q in data["quotes"]])


def instance(tier, family, level, seed):
    agents, share = TIERS[tier]
    post = random.Random(1000 * seed + 7)          # draws made after the build, the same at every level
    if family == "deadline":
        return _build(agents, share, "uneven", seed, (2, 3), deadline=level)
    if family == "fault":
        n = 3 * level + 1
        data = _build(agents, round(0.7 * 2.5 * agents / n) / agents, "uneven", seed, (2, 3), kinds=[("bft", level)])
        return data
    if family == "geography":
        if level in ("one", "two"):
            cities = [CITY["frankfurt"]] if level == "one" else [CITY["new-york"], CITY["singapore"]]
            return _build(agents, share, "uneven", seed, (2, 3), cities=cities)
        return _build(agents, share, level, seed, (2, 3))
    if family == "ties":
        data = _build(agents, share, "uneven", seed, (2, 3), price=(1.0, 1.0), cities=[CITY["frankfurt"]])
        return relabel(data, random.Random(f"{seed}-{level}")) if level else data

    if family == "modes":                           # every f >= 1 task allows CFT or BFT, every f = 0 task any mode
        data = _build(agents, share, "uneven", seed, (2, 3),
                      allow=lambda mode, f: ["bft", "cft"] if f else ["bft", "cft", "direct"])
        support = [post.random() < level for _ in data["agents"]]
        agents_ = [dict(a, modes=["bft", "direct"] + (["cft"] if ok else [])) for a, ok in zip(data["agents"], support)]
        return dict(data, agents=agents_)
    data = _build(agents, share, "uneven", seed, (2, 3))
    if family == "budget":
        if level is None:
            return data
        alone = cheapest_alone(data)
        return dict(data, tasks=[dict(t, budget=math.floor(level * alone[t["task_id"]]) if alone[t["task_id"]] else 1)
                                 for t in data["tasks"]])
    if family == "capacity":
        need = sum(KIND_SIZE[t["allowed_modes"][0], t["fault_tolerance"]] for t in data["tasks"])
        supply = math.ceil(need / level)
        most = max(3, math.ceil(supply / len(data["agents"])) + 1)
        slots = [0] * len(data["agents"])
        for _ in range(supply):                     # one slot at a time to a random agent with room
            slots[post.choice([i for i, s in enumerate(slots) if s < most])] += 1
        return dict(data, agents=[dict(a, capacity_slots=most, available_slots=s) for a, s in zip(data["agents"], slots)])
    if family == "messages":
        return dict(data, network=gen_hubs.scale_messages(data["network"], level))
    if family == "skills":
        names = [f"s{i}" for i in range(5)]
        need = [post.choice(names) for _ in data["tasks"]]
        hold = [[s for s in names if post.random() < level] for _ in data["agents"]]
        return dict(data, skills=["compute"] + names,
                    tasks=[dict(t, required_skills=["compute", s]) for t, s in zip(data["tasks"], need)],
                    agents=[dict(a, skills=["compute"] + h) for a, h in zip(data["agents"], hold)])
    raise ValueError(family)


if __name__ == "__main__":
    import time
    for family, levels in FAMILIES.items():
        for level in levels:
            t = time.perf_counter()
            data = instance(sys.argv[1] if len(sys.argv) > 1 else "S", family, level, 1)
            snap = parse_scenario(data)
            need = sum(committee_size(min(t.allowed_modes, key=lambda m: committee_size(m, t.fault_tolerance)),
                                      t.fault_tolerance) for t in snap.tasks)
            print(f"{family:9s} {str(level):5s} agents {len(snap.agents)}, tasks {len(snap.tasks)}, regions "
                  f"{len(snap.network.regions)}, min members {need}, free slots "
                  f"{sum(a.available_slots for a in snap.agents)} ({time.perf_counter() - t:.1f}s)")
