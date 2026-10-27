"""A fairer flow: each task's leader region is fixed before the flow, so the agreement messages are priced
exactly, as a price per member (throwaway, not recorded).

With the leader's region R fixed, a committee's planned cost is a sum over its members. Under the default cost
model, protocols-average-v1 (DECISIONS DEC-102, DEC-103; DESIGN section 2.9), with q a member's run, k its check and
r its ranking price:
  CFT leader (in R):   q + 2p(o,R) + p(R,c)                    (it runs the task)
  CFT follower a:      k + 2p(o,r_a) + 5 p(R,r_a)              (it checks the output)
  BFT leader (in R):   q + r + 2p(o,R) + p(R,c)                (every member runs and ranks)
  BFT follower a:      q + r + 2p(o,r_a) + p(r_a,c) + (6n-5) p(R,r_a)
plus 2p(c,o), the same for every committee of the task, and each member's share of the configured rates. Per task the flow has a leader node (1 unit, arcs to
the agents in R) and a follower node (n-1 units, arcs to every agent); an agent with both arcs is joined by a
node of capacity 1, so it is never both. That is still a pure min-cost flow, and its value is the exact
planned cost of the committees it picks with the leaders it picks (asserted against estimators.estimate).

Deadline: each arc also checks the time this member alone forces once R is known (still only a necessary
condition: the latency is a sum of maxima over the members); a CFT follower assumes the fastest possible leader. Budget: an arc is dropped when even
the cheapest committee through it is over budget (necessary, not sufficient).

What a flow cannot choose is each task's mode and leader region. The rule:
 1. options per task: every allowed (mode, R) with its cheapest committee alone; start from the cheapest.
 2. shortage: max flow at least cost; a task not fully served moves to its next untried option: another region
    of the same mode when its leader went unfilled, else the other mode.
 3. refine: after leaders (estimators.choose), each task takes its chosen leader's region (a task without a
    valid leader takes its next option) and the flow is solved again, until nothing changes or ROUNDS solves;
    the best plan seen (fewest unserved tasks, then least cost) is kept.
Tasks still unserved or without a valid leader go to repair (the planner on the leftover slots), as before.
"""
import time

import numpy as np

from methods import as_plan, check, repair                                  # noqa: F401 (sys.path set there)
from ortools.graph.python import min_cost_flow

from bft_mas.domain import Mode, committee_size
from bft_mas.estimators import ProtocolEstimators
from bft_mas.policies import eligibility_reason, remaining_microseconds

ROUNDS = 20


class Flow2:
    def __init__(self, snap):
        self.snap, self.est = snap, ProtocolEstimators(snap)
        est = self.est
        self.agents = sorted(snap.agents, key=lambda a: a.agent_id)
        self.ids = [a.agent_id for a in self.agents]
        names = sorted(r.name for r in snap.network.regions)
        self.names, ix = names, {r: i for i, r in enumerate(names)}
        self.ix = ix
        self.P = np.array([[est.price[a, b] for b in names] for a in names], dtype=np.int64)
        self.L = np.array([[est.latency[a, b] for b in names] for a in names], dtype=np.int64)
        self.ra = np.array([ix[est.region[a]] for a in self.ids], dtype=np.int64)
        self.slots = np.array([a.available_slots for a in self.agents], dtype=np.int64)
        self.o = ix[est.orchestrator]
        A = len(self.agents)
        self.tasks = list(snap.tasks)
        self.base = []
        for task in self.tasks:
            q = np.zeros(A, dtype=np.int64)
            e = np.zeros(A, dtype=np.int64)
            judged = np.zeros((4, A), dtype=np.int64)       # check price, check ms, ranking price, ranking ms
            has = np.zeros(A, dtype=bool)
            for j, a in enumerate(self.ids):
                x = est.quotes.get((task.task_id, a))
                if x is not None:
                    q[j], e[j], has[j] = x.compute_cost, x.execution_ms, True
                    judged[:, j] = [x.check_cost or 0, x.check_ms or 0, x.ranking_cost or 0, x.ranking_ms or 0]
            elig = {}
            for m in task.allowed_modes:
                elig[m] = np.array([has[j] and self.slots[j] > 0 and eligibility_reason(
                    a, task, m, snap, est.quotes.get((task.task_id, a.agent_id))) is None
                    for j, a in enumerate(self.agents)], dtype=bool)
            self.base.append(dict(q=q, e=e, kq=judged[0], kt=judged[1], rq=judged[2], rt=judged[3], elig=elig,
                                  c=ix[task.client_region],
                                  left=remaining_microseconds(task, snap), K0=2 * est.price[task.client_region, est.orchestrator]))
        self.rates = (snap.config.amendment_permille, snap.config.leader_change_permille)
        self.cache = {}
        self.options = [self._options(i) for i in range(len(self.tasks))]

    # ---- arcs of one task for one (mode, R) option -----------------------------------------------------------

    def arcs(self, i, option):
        key = (i, option)
        if key in self.cache:
            return self.cache[key]
        task, b = self.tasks[i], self.base[i]
        P, L, ra, o, c = self.P, self.L, self.ra, self.o, b["c"]
        setup = self.snap.config.setup_ms
        f = task.fault_tolerance
        m, R, th = option
        if R is None:                                   # f = 0: one member, any allowed mode, exact cost and time
            base_cost = b["q"] + 2 * P[o, ra] + P[ra, c]
            good, by_mode = {}, {}
            for md in task.allowed_modes:
                ranks = md == Mode.BFT                  # a lone BFT member still ranks its own output
                by_mode[md] = base_cost + (b["rq"] if ranks else 0)
                t = setup + L[o, ra] + b["e"] + L[ra, c] + self.est.agreement[md][f] + (b["rt"] if ranks else 0)
                good[md] = b["elig"][md] & (t * 1000 <= b["left"]) & (by_mode[md] + b["K0"] <= task.budget)
            lead = np.zeros(len(ra), dtype=bool)
            for g in good.values():
                lead |= g
            cost = np.full(len(ra), np.iinfo(np.int64).max // 4, dtype=np.int64)
            for md, g in good.items():
                cost = np.where(g, np.minimum(cost, by_mode[md]), cost)
            out = dict(n=1, lead=np.flatnonzero(lead), lcost=cost, foll=np.array([], dtype=np.int64), fcost=cost,
                       good={j: sorted((md for md, g in good.items() if g[j]), key=lambda md: (int(by_mode[md][j]), str(md)))
                             for j in np.flatnonzero(lead)})
            self.cache[key] = out
            return out
        n = committee_size(m, f)
        g = self.est.agreement[m][f]
        el = b["elig"][m]
        amend, change = self.rates

        def share(rate, amount):
            return -(-rate * amount // 1000)

        if m == Mode.BFT:                               # every member runs and ranks
            lcost = b["q"] + b["rq"] + 2 * P[o, R] + P[R, c]
            fcost = (b["q"] + b["rq"] + 2 * P[o, ra] + P[ra, c] + (6 * n - 5) * P[R, ra]
                     + share(change, 6 * (n - 1) * P[R, ra]))
            lt = setup + L[o, R] + b["e"] + b["rt"] + L[R, c] + g
            lead = el & (ra == R) & (lt * 1000 <= b["left"])
            ft = setup + L[o, ra] + b["e"] + b["rt"] + 9 * L[R, ra] + L[R, c] + g
            foll = el & (ft * 1000 <= b["left"])
        else:                                           # the leader runs, the followers check
            lcost = (b["q"] + 2 * P[o, R] + P[R, c] + share(amend, b["rq"]) + share(change, b["q"] + P[R, c]))
            fcost = (b["kq"] + 2 * P[o, ra] + 5 * P[R, ra] + share(amend, (2 * n - 1) * P[R, ra] + b["rq"])
                     + share(change, 6 * P[R, ra] + b["kq"]))
            lt = setup + L[o, R] + b["e"] + L[R, c] + g
            lead = el & (ra == R) & (lt * 1000 <= b["left"])
            fastest = int(b["e"][lead].min()) if lead.any() else 0
            ft = setup + L[o, R] + fastest + 4 * L[R, ra] + b["kt"] + L[R, c] + g
            foll = el & (ft * 1000 <= b["left"])
        if th is not None:
            # sufficient deadline check: cap the leader-follower latency (rho) and the slowest check (CFT) or
            # ranking (BFT); any committee built from these arcs then meets the deadline with the flow's leader
            rho, cap = th
            if m == Mode.BFT:
                room = b["left"] // 1000 - (setup + cap + 9 * rho + L[R, c] + g)
                lead &= (b["rt"] <= cap) & (L[o, R] + b["e"] <= room)
                foll &= (L[R, ra] <= rho) & (b["rt"] <= cap) & (L[o, ra] + b["e"] <= room)
            else:
                lead &= (setup + L[o, R] + b["e"] + 4 * rho + cap + L[R, c] + g) * 1000 <= b["left"]
                foll &= (L[R, ra] <= rho) & (b["kt"] <= cap)
        # budget: drop an arc when the cheapest committee through it (a lower bound) is over budget
        room = task.budget - b["K0"]
        fs = np.sort(fcost[foll])
        if lead.any() and len(fs) >= n - 1:
            lead &= lcost + fs[:n - 1].sum() <= room
        if lead.any() and len(fs) >= n - 1:
            foll &= fcost + lcost[lead].min() + fs[:n - 2].sum() <= room
        out = dict(n=n, lead=np.flatnonzero(lead), lcost=lcost, foll=np.flatnonzero(foll), fcost=fcost)
        self.cache[key] = out
        return out

    def alone(self, i, option):
        """The cheapest committee of this option alone (no slot competition): its decomposed cost, or None."""
        a = self.arcs(i, option)
        n = a["n"]
        if len(a["lead"]) == 0:
            return None
        if n == 1:
            return int(a["lcost"][a["lead"]].min()) + self.base[i]["K0"]
        foll = a["foll"]
        if len(foll) < n - 1:
            return None
        order = foll[np.lexsort((foll, a["fcost"][foll]))]
        top = set(order[:n - 1].tolist())
        s1 = int(a["fcost"][order[:n - 1]].sum())
        s2 = int(a["fcost"][order[:n]].sum()) if len(order) >= n else None
        best = None
        for j in a["lead"]:
            if j in top:
                if s2 is None:
                    continue
                v = int(a["lcost"][j]) + s2 - int(a["fcost"][j])
            else:
                v = int(a["lcost"][j]) + s1
            best = v if best is None or v < best else best
        return None if best is None else best + self.base[i]["K0"]

    def _options(self, i):
        task = self.tasks[i]
        if task.fault_tolerance == 0:
            return [(None, None, None)] if self.alone(i, (None, None, None)) is not None else []
        opts = []
        for m in sorted(task.allowed_modes, key=str):
            if m == Mode.DIRECT:
                continue
            for R in range(len(self.names)):
                v = self.alone(i, (m, R, None))
                if v is not None:
                    opts.append((v, str(m), R, (m, R, None)))
        return [x[3] for x in sorted(opts)]

    def safe_option(self, i, m, R):
        """The (m, R) option with the sufficient deadline check whose cheapest committee alone is cheapest."""
        b, L = self.base[i], self.L
        rhos = sorted(set(L[R, :].tolist()))
        times = b["rt"] if m == Mode.BFT else b["kt"]
        caps = sorted(set(times[b["elig"][m]].tolist()))
        best = None
        for rho in rhos:
            for C in caps:
                v = self.alone(i, (m, R, (rho, C)))
                if v is not None and (best is None or v < best[0]):
                    best = (v, (m, R, (rho, C)))
        return None if best is None else best[1]

    # ---- one flow ----------------------------------------------------------------------------------------------

    def solve(self, assign):
        """Max flow at least cost for one (mode, R) per task. Returns per task (members, leader) or None."""
        T, A = len(self.tasks), len(self.agents)
        S, sink = 0, 1 + 2 * T + A
        need = [self.arcs(i, assign[i])["n"] if assign[i] is not None else 0 for i in range(T)]
        K = sum(need) * A + 1
        tails, heads, caps, costs, meta = [], [], [], [], []
        nxt = sink + 1
        for i in range(T):
            if assign[i] is None:
                continue
            a = self.arcs(i, assign[i])
            tails += [S]; heads += [1 + i]; caps += [1]; costs += [0]; meta.append(None)
            if a["n"] > 1:
                tails += [S]; heads += [1 + T + i]; caps += [a["n"] - 1]; costs += [0]; meta.append(None)
            both = set(a["lead"].tolist()) & set(a["foll"].tolist())
            join = {}
            for j in both:
                join[j] = nxt
                tails += [nxt]; heads += [1 + 2 * T + j]; caps += [1]; costs += [0]; meta.append(None)
                nxt += 1
            for j in a["lead"]:
                tails += [1 + i]; heads += [join.get(j, 1 + 2 * T + j)]; caps += [1]
                costs += [int(a["lcost"][j]) * K + j]; meta.append((i, j, True))
            for j in a["foll"]:
                tails += [1 + T + i]; heads += [join.get(j, 1 + 2 * T + j)]; caps += [1]
                costs += [int(a["fcost"][j]) * K + j]; meta.append((i, j, False))
        for j in range(A):
            tails += [1 + 2 * T + j]; heads += [sink]; caps += [int(self.slots[j])]; costs += [0]; meta.append(None)
        mcf = min_cost_flow.SimpleMinCostFlow()
        mcf.add_arcs_with_capacity_and_unit_cost(np.array(tails, dtype=np.int64), np.array(heads, dtype=np.int64),
                                                 np.array(caps, dtype=np.int64), np.array(costs, dtype=np.int64))
        total = sum(need)
        supplies = np.zeros(nxt, dtype=np.int64)
        supplies[S], supplies[sink] = total, -total
        mcf.set_nodes_supplies(np.arange(nxt), supplies)
        status = mcf.solve_max_flow_with_min_cost()
        assert status == mcf.OPTIMAL, status
        flows = mcf.flows(np.arange(len(meta)))
        got = [dict(members=[], leader=None) for _ in range(T)]
        for x, mt in zip(flows, meta):
            if mt is not None and x > 0:
                i, j, is_lead = mt
                got[i]["members"].append(j)
                if is_lead:
                    got[i]["leader"] = j
        return got, need

    # ---- the whole method --------------------------------------------------------------------------------------

    def run(self, deadline_s=200):
        """Phase 1: options without the safe deadline check. Phase 2 (only when phase 1's best plan still has a
        task that misses its deadline): from that plan, such tasks take their safe option. Returns both bests."""
        t0 = time.perf_counter()
        T = len(self.tasks)
        idx = [0 if self.options[i] else None for i in range(T)]
        tried = [{0} if self.options[i] else set() for i in range(T)]
        first = self._search(idx, tried, False, t0, deadline_s)
        out = [first]
        if any("DEADLINE" in why for why in first["missed"].values()):
            out.append(self._search(list(first["idx"]), [set(x) for x in tried], True, t0, deadline_s))
        return out

    def _search(self, idx, tried, safe, t0, deadline_s):
        T, est = len(self.tasks), self.est
        best, solves, shortage_rounds, seen = None, 0, 0, set()
        while solves < ROUNDS and time.perf_counter() - t0 < deadline_s:
            assign = [self.options[i][idx[i]] if idx[i] is not None else None for i in range(T)]
            key = tuple(idx)
            if key in seen:
                break
            seen.add(key)
            got, need = self.solve(assign)
            solves += 1
            chosen, missed, short = {}, {}, []
            for i, task in enumerate(self.tasks):
                g = got[i]
                if assign[i] is None:
                    missed[task.task_id] = "NO_OPTION"
                    continue
                if len(g["members"]) < need[i]:
                    short.append(i)
                    missed[task.task_id] = "UNSERVED"
                    continue
                a = self.arcs(i, assign[i])
                members = tuple(sorted(self.ids[j] for j in g["members"]))
                # the flow's value is the exact planned cost of its committee with its leader
                m = assign[i][0]
                if m is None:
                    j = g["members"][0]
                    e0 = est.estimate(task, members, a["good"][j][0], self.ids[j])
                    assert int(a["lcost"][j]) + self.base[i]["K0"] == e0.total_cost, task.task_id
                    modes = a["good"][j]
                else:
                    flow_cost = int(a["lcost"][g["leader"]]) + sum(int(a["fcost"][j]) for j in g["members"] if j != g["leader"])
                    e0 = est.estimate(task, members, m, self.ids[g["leader"]])
                    assert flow_cost + self.base[i]["K0"] == e0.total_cost, (task.task_id, flow_cost, e0)
                    if assign[i][2] is not None:     # the safe check guarantees the deadline with the flow's leader
                        assert e0.latency_ms * 1000 <= self.base[i]["left"], task.task_id
                    modes = [m]
                pick, why = None, set()
                for md in modes:
                    e, reasons = est.choose(task, members, md)
                    if e is None:
                        why.update(reasons)
                    elif pick is None or e.total_cost < pick[2].total_cost:
                        pick = (md, members, e)
                if pick:
                    chosen[task.task_id] = pick
                else:
                    missed[task.task_id] = "+".join(sorted(why))
            score = (len(missed), sum(p[2].total_cost for p in chosen.values()))
            if best is None or score < best["score"]:
                best = dict(score=score, chosen=chosen, missed=missed, best_at=solves, idx=list(idx))
            # next assignment
            new = list(idx)
            if short:
                shortage_rounds += 1
                for i in short:
                    cur = self.options[i][idx[i]]
                    untried = [k for k in range(len(self.options[i])) if k not in tried[i]
                               and self.options[i][k][2] is None]
                    if got[i]["leader"] is None:     # no leader in R left: another region, same mode
                        pref = [k for k in untried if self.options[i][k][0] == cur[0]]
                    else:                            # followers short: the other mode
                        pref = [k for k in untried if self.options[i][k][0] != cur[0]]
                    pool = pref or untried
                    if pool:
                        new[i] = pool[0]
                        tried[i].add(pool[0])
            else:
                for i, task in enumerate(self.tasks):
                    if idx[i] is None:
                        continue
                    opts = self.options[i]
                    if task.task_id in chosen:
                        if opts[idx[i]][1] is None or opts[idx[i]][2] is not None:
                            continue                     # f = 0, or a safe option: keep it
                        md, _, e = chosen[task.task_id]
                        want = (md, self.ix[est.region[e.leader]], None)
                        if want in opts:
                            k = opts.index(want)
                            new[i] = k
                            tried[i].add(k)
                    elif task.task_id in missed:
                        cur = opts[idx[i]]
                        if safe and "DEADLINE" in missed[task.task_id] and cur[1] is not None:
                            # the safe option of the current (mode, R) first, then of the others by cost alone
                            plain = [o for o in opts if o[2] is None]
                            order = ([cur[:2]] if cur[2] is None else []) + [o[:2] for o in plain if o[:2] != cur[:2]]
                            moved = False
                            for m_, R_ in order:
                                s = self.safe_option(i, m_, R_)
                                if s is None:
                                    continue
                                if s not in opts:
                                    opts.append(s)
                                if opts.index(s) not in tried[i]:
                                    new[i] = opts.index(s)
                                    tried[i].add(new[i])
                                    moved = True
                                    break
                            if moved:
                                continue
                        untried = [k for k in range(len(opts)) if k not in tried[i] and (safe or opts[k][2] is None)]
                        if untried:
                            new[i] = untried[0]
                            tried[i].add(untried[0])
            if new == idx:
                break
            idx = new
        return dict(best, solves=solves, shortage_rounds=shortage_rounds)


def flow2_method(data, snap):
    """flow2 -> repair, for each phase's best; the cheaper plan wins. Returns (flow2 row, flow2+repair row,
    the committees for seeding)."""
    from collections import Counter
    t0 = time.perf_counter()
    f2 = Flow2(snap)
    t1 = time.perf_counter()
    bests = f2.run()
    t2 = time.perf_counter()
    row = dict(status="MISSED", seconds=t2 - t0, build=t1 - t0, loop=t2 - t1, phases=len(bests),
               solves=sum(b["solves"] for b in bests), shortage_rounds=sum(b["shortage_rounds"] for b in bests),
               served=max(len(b["chosen"]) for b in bests), missed=Counter(min(bests, key=lambda b: b["score"])["missed"].values()))
    plans, repair_s, reasons = [], 0.0, []
    for phase, b in enumerate(bests, 1):
        picks = [(t, md, m) for t, (md, m, _) in b["chosen"].items()]
        if not b["missed"]:
            cost = check(snap, as_plan(snap, f2.est, picks))
            if row["status"] != "ALL_SERVED" or cost < row["cost"]:
                row.update(status="ALL_SERVED", cost=cost, phase=phase)
            plans.append((cost, phase, picks, 0))
            continue
        t = time.perf_counter()
        fixed, rstatus = repair(data, b["chosen"])
        repair_s += time.perf_counter() - t
        if fixed is None:
            reasons.append(f"REPAIR_{rstatus}")
            continue
        cost = check(snap, as_plan(snap, f2.est, picks + fixed))
        plans.append((cost, phase, picks + fixed, len(b["missed"])))
    if not plans:
        b = min(bests, key=lambda b: b["score"])
        return row, dict(status="NO_PLAN", reason=reasons[-1], seconds=time.perf_counter() - t0, repair=repair_s,
                         repaired=len(b["missed"])), [(t, md, m) for t, (md, m, _) in b["chosen"].items()]
    cost, phase, picks, repaired = min(plans, key=lambda x: (x[0], x[1]))
    return row, dict(status="PLANNED", cost=cost, phase=phase, seconds=time.perf_counter() - t0, repair=repair_s,
                     repaired=repaired), picks
