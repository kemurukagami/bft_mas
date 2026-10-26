"""Bounded committee search for batches too large to enumerate.

For one task and mode, the cheapest committee led from each region is found exactly.
Once the leader's region is fixed, every member's cost is its compute price plus a
per-region message offset (DESIGN.md section 2), so the best committee is the
cheapest members across regions. When the deadline binds, the latency caps are enumerated.

`Search.greedy` builds one batch plan; the candidate pool for a task is its best committee
per mode and leader region plus the greedy plan's committee.

Under the cost model `protocols-v1` (DEC-99) the same holds with other price tags: a member's tag is its run
price times the model calls the worst case budgets, plus its own messages, plus an offset per region for its
link to the leader; and the latency bound depends only on the leader's radius and the longest run, so the caps
are the radius values, each with the longest run that still fits.
"""

import bisect

import numpy as np

from bft_mas.domain import Mode, PlanningSnapshot, TaskSpec, committee_size
from bft_mas.estimators import PAXOS_HOPS, PAXOS_MESSAGES_PER_FOLLOWER, PBFT_HOPS, PROTOCOLS_V1
from bft_mas.policies import remaining_microseconds


def protocol_network_ms(mode: Mode, f: int, to_orchestrator: int, to_client: int, radius: int, longest: int) -> int:
    """`protocols-v1`: the latency bound beyond setup and processing (DEC-99), from the leader's links to the
    orchestrator and the client, its radius, and the longest run (checks and rankings take as long)."""
    pair = 2 * radius
    dispatch, reply = to_orchestrator + radius, to_client + radius
    if mode == Mode.CFT:
        return dispatch + (f + 1) * (3 * longest + 10 * pair) + reply
    ranking_wait = dispatch + 2 * longest + pair + radius
    timeout = ranking_wait + 2 * radius + 2 * pair
    tail = max(ranking_wait + 2 * radius + 2 * pair, timeout * (2 ** f - 1) + 4 * pair)
    return dispatch + (longest + pair) + longest + tail + reply


def protocol_longest_run(mode: Mode, f: int, to_orchestrator: int, to_client: int, radius: int, room: int) -> int:
    """The longest run that keeps `protocol_network_ms` within `room` ms (-1 if none): the bound is linear in it."""
    zero = protocol_network_ms(mode, f, to_orchestrator, to_client, radius, 0)
    slope = protocol_network_ms(mode, f, to_orchestrator, to_client, radius, 1) - zero
    return (room - zero) // slope if room >= zero else -1


def _skyband(times, k):
    """Positions, in price order, of agents that can be among the k cheapest for some time limit:
    those with fewer than k cheaper agents that are at least as fast."""
    n = len(times)
    if n <= k:
        return np.arange(n)
    keep = list(range(k))
    fastest = sorted(int(x) for x in times[:k])      # the k smallest times seen so far
    position = k
    while position < n:
        hits = np.flatnonzero(times[position:] < fastest[-1])
        if hits.size == 0:
            break
        j = position + int(hits[0])
        keep.append(j)
        bisect.insort(fastest, int(times[j]))
        fastest.pop()
        position = j + 1
    return np.array(keep)


class Search:
    def __init__(self, snapshot: PlanningSnapshot, quotes: dict, pools: dict):
        """pools maps (task_id, mode) to the agent IDs that pass the eligibility policy."""
        self.snapshot = snapshot
        self.ids = [a.agent_id for a in snapshot.agents]
        index = {agent_id: i for i, agent_id in enumerate(self.ids)}
        regions = {region.name: r for r, region in enumerate(snapshot.network.regions)}
        self.regions = len(regions)
        self.region = np.array([regions[a.region] for a in snapshot.agents], dtype=np.int64)
        self.by_region = [np.flatnonzero(self.region == r) for r in range(self.regions)]
        self.price = np.zeros((self.regions, self.regions), dtype=np.int64)
        self.latency = np.zeros((self.regions, self.regions), dtype=np.int64)
        for link in snapshot.network.links:
            a, b = regions[link.region_a], regions[link.region_b]
            self.price[a, b] = self.price[b, a] = link.message_price
            self.latency[a, b] = self.latency[b, a] = link.latency_ms
        self.orchestrator = regions[snapshot.network.orchestrator_region]
        self.slots = np.array([a.available_slots for a in snapshot.agents], dtype=np.int64)
        self.agreement = {mode: dict(by_f) for mode, by_f in snapshot.config.agreement_ms}
        self.protocols = snapshot.config.cost_model == PROTOCOLS_V1
        self.tasks = {}
        for task in snapshot.tasks:
            compute = np.zeros(len(self.ids), dtype=np.int64)
            execution = np.zeros(len(self.ids), dtype=np.int64)
            masks = {}
            for mode in task.allowed_modes:
                eligible = [index[agent_id] for agent_id in pools[task.task_id, mode]]
                masks[mode] = np.zeros(len(self.ids), dtype=bool)
                masks[mode][eligible] = True
                for i in eligible:
                    quote = quotes[task.task_id, self.ids[i]]
                    compute[i], execution[i] = quote.compute_cost, quote.execution_ms
            # dispatched: when each member would finish executing, after its dispatch arrives
            dispatched = self.latency[self.orchestrator, self.region] + execution
            self.tasks[task.task_id] = (regions[task.client_region], compute, dispatched, masks, execution)

    def _latency(self, task: TaskSpec, mode: Mode, members, leader: int) -> int:
        client, _, dispatched, _, execution = self.tasks[task.task_id]
        members = np.asarray(members)
        followers = members[members != leader]
        lead = self.region[leader]
        radius = int(self.latency[lead, self.region[followers]].max()) if len(followers) else 0
        if self.protocols and mode != Mode.DIRECT:
            return (self.snapshot.config.setup_ms + self.agreement[mode][task.fault_tolerance]
                    + protocol_network_ms(mode, task.fault_tolerance, int(self.latency[self.orchestrator, lead]),
                                          int(self.latency[lead, client]), radius, int(execution[members].max())))
        if mode == Mode.BFT:
            network = PBFT_HOPS * radius + int(self.latency[self.region[members], client].max())
        else:
            network = (PAXOS_HOPS * radius if mode == Mode.CFT else 0) + int(self.latency[lead, client])
        return (self.snapshot.config.setup_ms + int(dispatched[members].max()) + network
                + self.agreement[mode][task.fault_tolerance])

    def _region_top(self, key, mask, k):
        """Per region: the k cheapest masked agents by key (ties by agent index)."""
        tops = []
        for agents in self.by_region:
            agents = agents[mask[agents]]
            if len(agents) > k:
                agents = agents[np.argpartition(key[agents], k - 1)[:k]]
            tops.append(agents[np.lexsort((agents, key[agents]))])
        return tops

    def _pick(self, tops, key, k, lead_region, follower_regions, follower_offset, leader_offset):
        """Leader in lead_region plus k-1 followers from follower_regions, minimising the cost.
        Returns (cost without the per-task constant, leader, members) or None."""
        if len(tops[lead_region]) == 0:
            return None
        pool = [tops[r] for r in follower_regions if len(tops[r])]
        if lead_region in follower_regions:
            candidates = np.concatenate(pool)
            if len(candidates) < k:
                return None
            score = key[candidates] + follower_offset[self.region[candidates]]
            chosen = candidates[np.lexsort((candidates, score))[:k]]
            local = chosen[self.region[chosen] == lead_region]
            if len(local) == 0:                    # force one member from the leader's region
                chosen = np.append(chosen[:-1], tops[lead_region][0])
                local = chosen[-1:]
            leader = int(local.min())
        else:                                      # the leader's region is allowed for the leader only
            leader = int(tops[lead_region][0])
            candidates = np.concatenate(pool) if pool else np.array([], dtype=np.int64)
            if len(candidates) < k - 1:
                return None
            score = key[candidates] + follower_offset[self.region[candidates]]
            chosen = np.append(candidates[np.lexsort((candidates, score))[:k - 1]], leader)
        cost = int((key[chosen] + follower_offset[self.region[chosen]]).sum()
                   + leader_offset - follower_offset[lead_region])
        return cost, leader, tuple(sorted(int(i) for i in chosen))

    def best_committees(self, task: TaskSpec, mode: Mode, usable=None, best_only=False):
        """Cheapest committee within budget and deadline for each leader region, as
        (planned total cost, leader index, member indices). With best_only, only the cheapest overall."""
        client, key, dispatched, masks, execution = self.tasks[task.task_id]
        price, latency, region, regions = self.price, self.latency, self.region, self.regions
        protocol = self.protocols and mode != Mode.DIRECT
        f = task.fault_tolerance
        if protocol:                                 # the model calls the worst case budgets, at run prices
            key = key * (2 * f + 3) if mode == Mode.CFT else key * 2
        times = execution if protocol else dispatched
        mask = masks[mode] & (self.slots > 0)
        if usable is not None:
            mask = mask & usable
        k = committee_size(mode, task.fault_tolerance)
        limit = remaining_microseconds(task, self.snapshot) // 1000      # latest latency in ms that still fits
        base = self.snapshot.config.setup_ms + self.agreement[mode][task.fault_tolerance]
        constant = 2 * int(price[client, self.orchestrator])            # submit and membership notice
        dispatch = 2 * price[self.orchestrator]                          # dispatch and completion, per region

        if k == 1:                                   # a single agent in any mode: it leads itself
            cost = key + dispatch[region] + price[region, client] + constant
            if protocol:
                took = np.array([protocol_network_ms(mode, f, int(latency[self.orchestrator, r]), int(latency[r, client]),
                                                     0, int(e)) for r, e in zip(region, execution)], dtype=np.int64)
                ok = mask & (took + base <= limit) & (cost <= task.budget)
            else:
                ok = mask & (dispatched + latency[region, client] + base <= limit) & (cost <= task.budget)
            results = []
            for agents in self.by_region:
                agents = agents[ok[agents]]
                if len(agents):
                    i = int(agents[np.lexsort((agents, cost[agents]))[0]])
                    results.append((int(cost[i]), i, (i,)))
            return [min(results)] if best_only and results else results

        tops = self._region_top(key, mask, k)
        has = np.array([len(top) > 0 for top in tops])
        if not has.any():
            return []
        candidates = np.concatenate(tops)
        candidate_region = region[candidates]
        skyband, capped = {}, {}

        def capped_tops(time_left):
            """Per region: the k cheapest agents that finish executing within time_left."""
            if not skyband:                          # built once per call, and only when a deadline binds
                for r, agents in enumerate(self.by_region):
                    agents = agents[mask[agents]]
                    agents = agents[np.lexsort((agents, key[agents]))]
                    keep = _skyband(times[agents], k)
                    skyband[r] = (agents[keep], times[agents][keep])
            if time_left not in capped:
                capped[time_left] = [skyband[r][0][skyband[r][1] <= time_left][:k] for r in range(regions)]
            return capped[time_left]

        def offsets(lead_region):
            if protocol and mode == Mode.CFT:            # DESIGN 9.8's coefficient, versions member to member
                a = 7 * k + 7 * f - 7 + 2 * (f + 1) * (k - 1)
                return dispatch + a * price[lead_region], int(dispatch[lead_region] + (f + 1) * price[lead_region, client])
            if protocol:                                 # DESIGN 9.7's planned worst case
                follower = dispatch + price[:, client] + (7 + 6 * f) * (k - 1) * price[lead_region]
                return follower, int(dispatch[lead_region] + price[lead_region, client])
            if mode == Mode.CFT:
                follower = dispatch + PAXOS_MESSAGES_PER_FOLLOWER * price[lead_region]
            else:                                    # replies to the client, and the primary-centric bound
                follower = dispatch + price[:, client] + 4 * (k - 1) * price[lead_region]
            return follower, int(dispatch[lead_region] + price[lead_region, client])

        def within_deadline(lead_region, follower, leader_offset, bound):
            """Cheapest committee led from lead_region that meets the deadline, below bound."""
            radius, reply = latency[lead_region], latency[:, client]
            caps = []                                # (allowed follower regions, time left for dispatch + execution)
            for cap in sorted(set(int(x) for x in radius[has])):
                near = has & (radius <= cap)
                if protocol:                         # the radius cap fixes the bound up to the longest run
                    longest = protocol_longest_run(mode, f, int(latency[self.orchestrator, lead_region]),
                                                   int(latency[lead_region, client]), cap, limit - base)
                    if longest >= 0:
                        caps.append((near, longest))
                    continue
                if mode == Mode.CFT:
                    time_left = limit - base - PAXOS_HOPS * cap - int(latency[lead_region, client])
                    if time_left >= 0:
                        caps.append((near, time_left))
                    continue
                own_reply = int(reply[lead_region])
                for reply_cap in sorted(set(int(x) for x in reply[near]) | {own_reply}):
                    allowed = near & (reply <= reply_cap)
                    if (reply_cap < own_reply or not allowed.any() or int(radius[allowed].max()) != cap
                            or max(int(reply[allowed].max()), own_reply) != reply_cap):
                        continue                     # same regions as a tighter cap, or the primary cannot reply
                    time_left = limit - base - PBFT_HOPS * cap - reply_cap
                    if time_left >= 0:
                        caps.append((allowed, time_left))
            if not caps:
                return None
            # lower bound per cap: ignore the time filter and the leader-membership rule
            allowed = np.array([c[0] for c in caps])
            scores = np.where(allowed[:, candidate_region],
                              (key[candidates] + follower[candidate_region]).astype(float)[None, :], np.inf)
            if scores.shape[1] < k:
                scores = np.concatenate([scores, np.full((len(caps), k - scores.shape[1]), np.inf)], axis=1)
            cheapest = np.sort(np.partition(scores, k - 1, axis=1)[:, :k], axis=1)
            lower = np.where(allowed[:, lead_region], cheapest.sum(axis=1) + (leader_offset - follower[lead_region]),
                             cheapest[:, :k - 1].sum(axis=1) + float(key[tops[lead_region][0]]) + leader_offset)
            best = None
            for c in np.argsort(lower, kind="stable"):
                if not np.isfinite(lower[c]) or lower[c] >= bound or (best is not None and lower[c] >= best[0]):
                    break
                near, time_left = caps[c]
                found = self._pick(capped_tops(time_left), key, k, lead_region,
                                   [int(r) for r in np.flatnonzero(near)], follower, leader_offset)
                if found is not None and (best is None or found[0] < best[0]):
                    best = found
            return best

        found, pending = {}, []
        for lead_region in (int(r) for r in np.flatnonzero(has)):
            follower, leader_offset = offsets(lead_region)
            relaxed = self._pick(tops, key, k, lead_region, range(regions), follower, leader_offset)
            if relaxed is None:
                continue
            if self._latency(task, mode, relaxed[2], relaxed[1]) <= limit:
                found[lead_region] = relaxed         # the unconstrained optimum meets the deadline
            else:                                    # its cost is a lower bound for this leader region
                pending.append((relaxed[0], lead_region, follower, leader_offset))
        best_cost = min((r[0] for r in found.values()), default=np.inf)
        for cost, lead_region, follower, leader_offset in sorted(pending, key=lambda x: x[:2]):
            if best_only and cost >= best_cost:
                break                                # no remaining leader region can do better
            constrained = within_deadline(lead_region, follower, leader_offset, best_cost if best_only else np.inf)
            if constrained is not None:
                found[lead_region] = constrained
                best_cost = min(best_cost, constrained[0])
        results = [(cost + constant, leader, members) for cost, leader, members in found.values()
                   if cost + constant <= task.budget]
        return [min(results)] if best_only and results else results

    def greedy(self):
        """One committee per task within capacity, as {task_id: (mode, member indices)}, or None.
        Least-flexible task first; a task that finds no committee moves to the front for a retry."""
        def slack(task):
            return max(int((self.tasks[task.task_id][3][mode] & (self.slots > 0)).sum())
                       - committee_size(mode, task.fault_tolerance) for mode in task.allowed_modes)

        order = sorted(self.snapshot.tasks, key=lambda task: (slack(task), task.task_id))
        for _ in range(len(order)):
            remaining, plan, stuck = self.slots.copy(), {}, None
            for task in order:
                options = [(cost, mode, members) for mode in sorted(task.allowed_modes)
                           for cost, _, members in self.best_committees(task, mode, remaining > 0, best_only=True)]
                if not options:
                    stuck = task
                    break
                _, mode, members = min(options)
                remaining[list(members)] -= 1
                plan[task.task_id] = (mode, members)
            if stuck is None:
                return plan
            if order[0] is stuck:
                return None
            order = [stuck] + [task for task in order if task is not stuck]
        return None
