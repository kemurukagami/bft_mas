"""The BFT protocol state machine (`protocols/bft.py`, DESIGN.md section 9.7), on a small deterministic
network that these tests control: every message takes `delay(kind, sender, receiver)` µs, or is lost
when that returns None. Members are a1 ... a(3f+1); the primary of view 0 is the leader. The random-schedule
tests also run the broadcast variant (`protocols/bft_rank_broadcast.py`, DEC-153); its own tests are in
`test_bft_rank_broadcast.py`."""

from collections import Counter
import heapq
import random

import pytest

from bft_mas.protocols.bft import (
    Context, Keys, Member, ReplyCollector, best_certificate, primaries, proof_view, rule, upper_median, valid_bundle,
)
from bft_mas.protocols import bft_rank_broadcast
from bft_mas.simulation.records import Byzantine
from bft_mas.workloads import RESULT_POLICIES, canonical_bytes, digest

POLICY = RESULT_POLICIES["exact-output-v1"]
TIMING = {"output_wait": 500_000, "ranking_wait": 20_000, "view_timeout": 1_000_000}
# The broadcast variant: one ranking deadline from the start, and the margin before it.
TIMING_BROADCAST = {**TIMING, "ranking_deadline": 300_000, "ranking_margin": 60_000}


def text(word: str) -> str:
    return canonical_bytes({"answer": word}).decode()


def quality_judge(quality):
    """An honest judge: own output first, then by `quality` (higher first), then a per-member order."""
    def judge(me, own, values):
        others = [d for d in values if d != own]
        others.sort(key=lambda d: (-quality.get(values[d]["answer"], 0), digest([me, d])))
        return ([own] if own in values else []) + others
    return judge


class Net:
    def __init__(self, f=1, answers=None, behaviors=None, leader="a1", delay=None, quality=None,
                 run_us=None, ranking_us=10_000, crashed_at=None, keyring=None, broadcast=False):
        """`keyring`, if given, is (keys that verify, {member: its signer}), e.g. real Ed25519 keys.
        `broadcast`: members are `bft_rank_broadcast.Member`s with `TIMING_BROADCAST`."""
        self.members_ids = tuple(f"a{i}" for i in range(1, 3 * f + 2))
        self.ctx = Context("t1", "att1", self.members_ids, primaries(self.members_ids, leader), f, POLICY)
        self.keys = Keys("secret", self.members_ids) if keyring is None else keyring[0]
        signers = {} if keyring is None else keyring[1]
        answers = answers or {m: m for m in self.members_ids}
        judge = quality_judge(quality or {})
        behaviors = behaviors or {}
        cls, timing = (bft_rank_broadcast.Member, TIMING_BROADCAST) if broadcast else (Member, TIMING)
        self.members = {m: cls(self.ctx, m, self.keys, timing, judge, behaviors.get(m), signers.get(m))
                        for m in self.members_ids}
        self.client = ReplyCollector(self.ctx, self.keys)
        self.delay = delay or (lambda kind, s, r: 1_000)
        self.ranking_us = ranking_us
        self.crashed_at = crashed_at or {}
        self.queue, self.seq = [], 0
        self.sent = Counter()
        self.accepted_at = None
        self.decided = {}
        self.journal = []
        for m in self.members_ids:
            self._push(0, m, "start", None)
            self._push((run_us or {}).get(m, 100_000), m, "output", text(answers[m]))

    def _push(self, at, member, kind, data):
        self.seq += 1
        heapq.heappush(self.queue, (at, self.seq, member, kind, data))

    def _alive(self, member, now):
        return member not in self.crashed_at or now < self.crashed_at[member]

    def _act(self, now, member, actions):
        for action in actions:
            if action[0] == "send":
                _, to, kind, body = action
                self.sent[kind] += 1
                d = self.delay(kind, member, to)
                if d is not None:
                    self._push(now + d, to, "message", (member, kind, body))
            elif action[0] == "reply":
                self.sent["reply"] += 1
                d = self.delay("reply", member, "client")
                if d is not None:
                    self._push(now + d, "client", "reply", (member, action[1]))
            elif action[0] == "timer":
                self._push(action[2], member, "timer", action[1])
            elif action[0] == "rank":
                self._push(now + self.ranking_us, member, "ranked", None)
            elif action[0] == "decided":
                self.decided[member] = action[1]
            elif action[0] == "log":
                self.journal.append((now, member, action[1], action[2]))

    def run(self, until=10_000_000):
        while self.queue:
            now, seq, member, kind, data = heapq.heappop(self.queue)
            if now > until:
                heapq.heappush(self.queue, (now, seq, member, kind, data))   # kept, so run() can resume
                break
            if member == "client":
                self.client.receive(now, data[0], data[1])
                ok, result = self.client.accepted()
                if ok and self.accepted_at is None:
                    self.accepted_at, self.result = now, result
                continue
            if not self._alive(member, now):
                continue
            m = self.members[member]
            if kind == "start":
                actions = m.on_start(now)
            elif kind == "output":
                actions = m.on_output(now, data)
            elif kind == "ranked":
                actions = m.on_ranked(now)
            elif kind == "timer":
                actions = m.on_timer(now, data)
            else:
                actions = m.on_message(now, *data)
            self._act(now, member, actions)
        return self

    def honest(self, liars=()):
        return [m for m in self.members_ids if m not in liars and m not in self.crashed_at]

    def bundles(self, liars=()):
        """Bundle digests decided by the honest members."""
        return {self.members[m].decided[1] for m in self.honest(liars) if self.members[m].decided}

    def logged(self, event):
        return [(t, m, d) for t, m, e, d in self.journal if e == event]


def byz(agent, **behavior):
    return Byzantine("b-" + agent, "t1", agent, **behavior)


# -- the rule -----------------------------------------------------------------------------------

def ranking(net, ranker, words):
    """A signed ranking by `ranker` listing the given members' outputs (by answer word = author)."""
    signer = net.keys.signer(ranker)
    order = []
    for author in words:
        d = digest({"answer": author})
        sig = net.keys.signer(author).sign(net.ctx.stamp("output", author=author, digest=d))["sig"]
        order.append({"digest": d, "signed_by": [[author, sig]]})
    return signer.sign(net.ctx.stamp("ranking", ranker=ranker, order=order))


def test_upper_median():
    assert upper_median([1, 1, 2, 4]) == 2 and upper_median([1, 3, 1]) == 1 and upper_median([4]) == 4


def test_rule_on_the_lift_example():
    # a1 wrote x, a2 y, a3 c; a4 lies and ranks x first (DESIGN.md section 9.7, X22).
    net = Net()
    words = {"a1": "a1", "a2": "a2", "a3": "a3", "a4": "a4"}
    r = {"a1": ["a1", "a2", "a3", "a4"], "a2": ["a2", "a1", "a3", "a4"],
         "a3": ["a3", "a2", "a1", "a4"], "a4": ["a1", "a4", "a3", "a2"]}
    x = digest({"answer": words["a1"]})
    three = [ranking(net, m, r[m]) for m in ("a1", "a3", "a4")]
    assert valid_bundle(net.ctx, net.keys, three)
    out = rule(net.ctx, three)
    assert out["result"] == x and out["candidates"][x]["places"] == [1, 3, 1] and out["authors"] == ["a1"]
    four = [ranking(net, m, r[m]) for m in ("a1", "a2", "a3", "a4")]
    out = rule(net.ctx, four)
    y = digest({"answer": "a2"})
    assert out["candidates"][x]["score"] == out["candidates"][y]["score"] == 2          # a tie
    assert out["result"] == min((x, y), key=lambda d: out["candidates"][d]["tie_key"])


def test_tie_break_ignores_signatures_ranker_ids_and_the_task():
    # DEC-173: the same ranking orders break a tie the same way under other keys, other member
    # names, another task and another order of the rankings in the bundle.
    r = {"a1": ["a1", "a2", "a3", "a4"], "a2": ["a2", "a1", "a3", "a4"],
         "a3": ["a3", "a2", "a1", "a4"], "a4": ["a1", "a4", "a3", "a2"]}
    net = Net()
    out = rule(net.ctx, [ranking(net, m, r[m]) for m in ("a1", "a2", "a3", "a4")])
    x, y = digest({"answer": "a1"}), digest({"answer": "a2"})
    assert out["candidates"][x]["score"] == out["candidates"][y]["score"]               # a tie
    other = Net()
    other.keys = Keys("another secret", other.members_ids)
    other.ctx = Context("t9", "att9", other.members_ids, primaries(other.members_ids, "a3"), 1, POLICY)
    names = {"a1": "a4", "a2": "a3", "a3": "a2", "a4": "a1"}       # rankers renamed, authors kept
    again = rule(other.ctx, [ranking(other, names[m], r[m]) for m in ("a4", "a2", "a3", "a1")])
    assert again["bundle_digest"] != out["bundle_digest"] and again["tie_basis"] == out["tie_basis"]
    assert again["result"] == out["result"]
    assert {d: c["tie_key"] for d, c in again["candidates"].items()} == {d: c["tie_key"] for d, c in out["candidates"].items()}
    # a different order in one ranking changes the basis
    changed = rule(net.ctx, [ranking(net, m, r[m] if m != "a3" else ["a3", "a1", "a2", "a4"])
                             for m in ("a1", "a2", "a3", "a4")])
    assert changed["tie_basis"] != out["tie_basis"]


def test_rule_candidates_need_f_plus_1_listings_and_unlisted_go_last():
    net = Net()
    bundle = [ranking(net, "a1", ["a1", "a4"]), ranking(net, "a2", ["a2", "a1"]), ranking(net, "a3", ["a3", "a1"])]
    out = rule(net.ctx, bundle)
    # a4's output is listed once (< f+1 = 2), a2's and a3's once each: only a1's output is a candidate.
    assert list(out["candidates"]) == [digest({"answer": "a1"})]
    assert out["candidates"][digest({"answer": "a1"})]["places"] == [1, 1, 1]
    two = [ranking(net, "a1", ["a1", "a2"]), ranking(net, "a2", ["a2"]), ranking(net, "a3", ["a3", "a1"])]
    out = rule(net.ctx, two)
    a1 = digest({"answer": "a1"})
    assert out["candidates"][a1]["places"] == [1, 2, 1]        # a2 does not list a1: placed after its one entry
    assert rule(net.ctx, [ranking(net, m, [m]) for m in ("a1", "a2", "a3")])["result"] is None


def test_rule_leaves_out_an_author_that_signed_two_outputs():
    net = Net()
    s4 = net.keys.signer("a4")
    def entry(word):
        d = digest({"answer": word})
        return {"digest": d, "signed_by": [["a4", s4.sign(net.ctx.stamp("output", author="a4", digest=d))["sig"]]]}
    rankings = []
    for ranker, word in (("a1", "p"), ("a2", "q"), ("a3", "p")):
        signer = net.keys.signer(ranker)
        rankings.append(signer.sign(net.ctx.stamp("ranking", ranker=ranker, order=[entry(word)])))
    out = rule(net.ctx, rankings)
    assert out["excluded_authors"] == ["a4"] and out["result"] is None


def test_sum_of_places_would_flip_but_the_median_does_not():
    places_x, places_y = [1] * 5 + [7] * 2, [2] * 5 + [1] * 2
    assert sum(places_y) < sum(places_x) and upper_median(places_x) < upper_median(places_y)


# -- normal case --------------------------------------------------------------------------------

def test_normal_case_decides_one_bundle_with_the_counted_messages():
    net = Net(quality={"a2": 5}).run()
    assert len(net.bundles()) == 1 and len(net.decided) == 4
    assert net.accepted_at is not None and net.result == digest({"answer": "a2"})
    n = 4
    assert net.sent == {"output": n * (n - 1), "ranking": n - 1, "pre_prepare": n - 1, "prepare": (n - 1) ** 2,
                        "commit": n * (n - 1), "reply": n}
    assert sum(net.sent.values()) + n == 3 * n * n - 1        # with the dispatch: DESIGN.md section 9.7
    assert not net.logged("proof") and not net.logged("view_change")


def test_f2_normal_case():
    net = Net(f=2, quality={"a5": 3}).run()
    assert len(net.bundles()) == 1 and len(net.decided) == 7 and net.result == digest({"answer": "a5"})


def test_every_member_ranks_its_own_output_first():
    net = Net().run()
    for m in net.members_ids:
        assert net.members[m].ranking["order"][0]["digest"] == digest({"answer": m})


# -- faulty primaries ---------------------------------------------------------------------------

def test_a_silent_primary_is_replaced():
    net = Net(behaviors={"a1": byz("a1", silent_primary=True)}).run()
    assert len(net.bundles(liars=("a1",))) == 1
    assert all(net.members[m].decided[0] == 1 for m in ("a2", "a3", "a4"))   # decided in view 1
    assert net.accepted_at is not None


def test_a_crashed_primary_is_replaced():
    net = Net(crashed_at={"a1": 1}).run()
    assert len(net.bundles()) == 1 and {m: net.members[m].decided[0] for m in net.honest()} == {
        "a2": 1, "a3": 1, "a4": 1}


def test_an_equivocating_primary_is_exposed_by_the_prepares():
    # a1 sends a2 a bundle without a3's ranking, and the others the full bundle.
    net = Net(behaviors={"a1": byz("a1", equivocate_to=("a2",), equivocate_omit=("a3",))}).run()
    proofs = net.logged("proof")
    assert proofs and all(d["kind"] == "two_headers" and d["primary"] == "a1" for _, _, d in proofs)
    assert len(net.bundles(liars=("a1",))) == 1 and net.accepted_at is not None
    held = [net.members[m].proofs for m in ("a2", "a3", "a4")]
    assert all(h and h[0] == (0, "two_headers") for h in held)


def test_an_honest_primary_is_never_framed_by_a_forged_prepare():
    net = Net(behaviors={"a4": byz("a4", forge_prepare=True)}).run()
    assert not net.logged("proof") and not net.logged("view_change")
    assert all("a4" in net.members[m].forgers for m in ("a1", "a2", "a3"))
    assert len(net.bundles(liars=("a4",))) == 1 and net.accepted_at is not None


def test_an_invalid_bundle_is_proof():
    net = Net()
    header_bundle = [ranking(net, "a1", ["a1"]), ranking(net, "a2", ["a2"])]      # two rankings: too few
    header = net.keys.signer("a1").sign(net.ctx.stamp("header", view=0, primary="a1",
                                                       bundle_digest=digest(header_bundle)))
    assert proof_view(net.ctx, net.keys, {"kind": "invalid_bundle", "header": header, "bundle": header_bundle}) == 0
    forged = {**header, "primary": "a2"}
    assert proof_view(net.ctx, net.keys, {"kind": "invalid_bundle", "header": forged, "bundle": header_bundle}) is None


# -- members that lie ---------------------------------------------------------------------------

def test_an_output_sent_to_some_members_only():
    net = Net(behaviors={"a4": byz("a4", output_to=("a1",))}, quality={"a4": 9}).run()
    assert len(net.bundles(liars=("a4",))) == 1 and net.accepted_at is not None
    # a4's output is listed by a1 and by a4 itself, which is f+1 = 2 rankings: a candidate.
    out = net.members["a2"].decided[2]
    assert digest({"answer": "a4"}) in out["candidates"]


def test_an_output_equivocation_leaves_the_author_out():
    outputs = ((("a1", "a2"), text("p")), (("a3",), text("q")))
    net = Net(behaviors={"a4": byz("a4", outputs=outputs)}).run()
    out = net.members["a1"].decided[2]
    assert out["excluded_authors"] == ["a4"] and len(net.bundles(liars=("a4",))) == 1


def test_a_colluding_primary_and_member_lift_an_honest_output():
    # a1 (primary) and a4 lie: a4 ranks a2's output first, and a1 also ranks it first and leaves out
    # a3's ranking. Honest a3 prefers its own; the lift gives a2's output the best score.
    behaviors = {"a1": byz("a1", favor=("a2",), omit=("a3",)), "a4": byz("a4", favor=("a2",))}
    net = Net(behaviors=behaviors).run()
    assert net.result == digest({"answer": "a2"})


@pytest.mark.parametrize("broadcast", [False, True])
@pytest.mark.parametrize("seed", range(150))
def test_honest_members_never_decide_different_bundles(seed, broadcast):
    """Random delays, losses of up to 10% of messages, and one or two members that lie in random ways."""
    rng = random.Random(seed)
    f = 1 if seed % 3 else 2
    n = 3 * f + 1
    ids = [f"a{i}" for i in range(1, n + 1)]
    liars = rng.sample(ids, f)
    leader = liars[0] if seed % 2 == 0 else rng.choice(ids)      # the primary lies in at least half the runs
    split = rng.sample(ids, n // 2)
    options = [
        dict(equivocate_to=tuple(split), equivocate_omit=tuple(rng.sample([m for m in ids if m not in split], 1))),
        dict(equivocate_to=tuple(split), equivocate_omit=tuple(rng.sample(ids, 1)), skip=("commit",)),
        dict(silent_primary=True), dict(forge_prepare=True), dict(favor=tuple(rng.sample(ids, 1))),
        dict(omit=tuple(rng.sample(ids, f))), dict(skip=("commit",)), dict(skip=("prepare", "view_change")),
        dict(output_to=tuple(rng.sample(ids, 2))),
    ]
    behaviors = {m: byz(m, **rng.choice(options)) for m in liars}
    lossy = rng.random() < 0.5

    def delay(kind, s, r):
        if lossy and rng.random() < 0.1:
            return None
        return rng.randint(1, 300_000)

    net = Net(f=f, behaviors=behaviors, leader=leader, delay=delay, broadcast=broadcast,
              run_us={m: rng.randint(50_000, 400_000) for m in ids}).run(until=60_000_000)
    assert len(net.bundles(liars=liars)) <= 1
    results = {net.members[m].decided[2]["result"] for m in ids if m not in liars and net.members[m].decided}
    assert len(results) <= 1
    if net.accepted_at is not None:
        assert net.result in results


def split_attack(liars):
    """The attack of the test below, by `liars` (a1, the primary, and possibly a4). a1 sends a2 and a4 one
    bundle and a3 another; each liar prepares (a4 only; a primary does not prepare) and commits each bundle to
    the honest member that holds it, signing only as itself. Messages between a2 and a3 are slow, which an
    asynchronous network allows, so neither sees the other's header before it decides. Returns the net."""
    behaviors = {"a1": byz("a1", equivocate_to=("a3",), equivocate_omit=("a2",))}

    def delay(kind, s, r):
        if s in liars and kind not in ("output", "ranking", "pre_prepare"):
            return None                          # the liars' own protocol messages: replaced by the ones below
        if {s, r} == {"a2", "a3"}:
            return 3_000_000
        return 1_000
    net = Net(behaviors=behaviors, delay=delay)
    t = 0
    while not (0 in net.members["a2"].accepted and 0 in net.members["a3"].accepted):
        t += 10_000
        assert t < 1_000_000, "the primary never proposed"
        net.run(until=t)
    for honest in ("a2", "a3"):
        header = net.members[honest].accepted[0]
        for liar in liars:
            signer = net.keys.signer(liar)
            if liar != "a1":
                prepare = signer.sign(net.ctx.stamp("prepare", view=0, sender=liar, header=header))
                net._push(t + 1_000, honest, "message", (liar, "prepare", {"prepare": prepare}))
            commit = signer.sign(net.ctx.stamp("commit", view=0, bundle_digest=header["bundle_digest"], sender=liar))
            net._push(t + 2_000, honest, "message", (liar, "commit", {"commit": commit}))
    return net.run(until=t + 500_000)


def test_more_than_f_liars_can_split_the_honest_members():
    """The bound of the property above (DECISIONS DEC-123, test D): with f + 1 = 2 liars in a committee
    of f = 1, honest members decide different bundles."""
    net = split_attack(("a1", "a4"))
    decided = {m: net.members[m].decided for m in ("a2", "a3")}
    assert all(decided.values()), {m: net.members[m].evidence() for m in decided}
    assert decided["a2"][1] != decided["a3"][1]                     # two bundles decided in view 0
    assert len(net.bundles(liars=("a1", "a4"))) == 2


def test_f_liars_cannot_split_the_honest_members():
    """The same attack by the primary alone (f = 1 liar): honest a4 prepares the bundle it holds for
    everyone, so a3 sees a second header and no two honest members decide different bundles."""
    net = split_attack(("a1",))
    assert len(net.bundles(liars=("a1",))) <= 1
    assert any(d["kind"] == "two_headers" for _, _, d in net.logged("proof"))


def hidden_vote_attack(broadcast, seed, stall):
    """The attacks of DESIGN X46 (DEC-162). a1, the primary and the only liar (f = 1), sends a2 and a4 one valid
    bundle and a3 another, and its commit to a4 only. With `broadcast` both bundles hold all n rankers, since a1
    signs two rankings of its own; otherwise the second leaves out a3's. Messages from and to a4 are then slow,
    except a2's prepare and commit to it, so the view change hears a2, a3 and a1, which reports no certificate.
    With `stall`, a3's prepare reaches a2 late: a2 is prepared, commits, and a4 decides in view 0. Returns the
    net and the digests of the two bundles."""
    rng = random.Random(seed)
    ids = ("a1", "a2", "a3", "a4")
    taste = {m: rng.sample(ids, 4) for m in ids}
    late, stage = 30_000_000, {"cut": False, "liar_votes": False}

    def delay(kind, s, r):
        if s == "a1" and (kind in ("pre_prepare", "view_change", "reply", "new_view")
                          or kind in ("prepare", "commit") and not stage["liar_votes"]):
            return None                          # the liar's own messages: replaced by the ones below
        if not stage["cut"]:
            return 1_000
        if kind in ("prepare", "commit") and (s, r) == ("a2", "a4"):
            return 1_000
        if "a4" in (s, r) and r != "client":
            # with `stall`, a4's prepare still reaches a2, which is then prepared
            return 1_000 if stall and (kind, s, r) == ("prepare", "a4", "a2") else late
        if stall and (kind, s, r) == ("prepare", "a3", "a2"):
            return 20_000
        return 1_000

    net = Net(delay=delay, broadcast=broadcast)
    for member in net.members.values():
        member.judge = lambda me, own, values: sorted(values, key=lambda d: taste[me].index(values[d]["answer"]))
    t = 0
    while 0 not in net.members["a1"].accepted:
        t += 250
        assert t < 2_000_000, "the primary never proposed"
        net.run(until=t)
    stage["cut"] = True
    signer, rankings = net.keys.signer("a1"), net.members["a1"].rankings
    first = [rankings[m] for m in ids]
    if broadcast:
        own = list(reversed(rankings["a1"]["order"]))
        second = [signer.sign(net.ctx.stamp("ranking", ranker="a1", order=own))] + first[1:]
    else:
        second = [x for x in first if x["ranker"] != "a3"]
    headers = {}
    for name, bundle in (("first", first), ("second", second)):
        headers[name] = signer.sign(net.ctx.stamp("header", view=0, primary="a1", bundle_digest=digest(bundle)))
    for m in ("a2", "a3", "a4"):
        header, bundle = (headers["second"], second) if m == "a3" else (headers["first"], first)
        net._push(t + 900, m, "message", ("a1", "pre_prepare", {"header": header, "bundle": bundle}))
    d = headers["first"]["bundle_digest"]
    commit = signer.sign(net.ctx.stamp("commit", view=0, bundle_digest=d, sender="a1"))
    net._push(t + 1_500, "a4", "message", ("a1", "commit", {"commit": commit}))
    report = signer.sign(net.ctx.stamp("view_change", view=1, sender="a1", ranking=rankings["a1"], prepared=None,
                                       proof=None))
    for m in ("a2", "a3"):
        net._push(t + 60_000, m, "message", ("a1", "view_change", {"view_change": report}))
    net.run(until=t + 55_000)
    stage["liar_votes"] = True
    net.run(until=t + 20_000_000)
    return net, d, headers["second"]["bundle_digest"]


@pytest.mark.parametrize("broadcast", [False, True])
@pytest.mark.parametrize("seed", range(20))
def test_a_vote_shown_to_one_member_does_not_split_the_others(seed, broadcast):
    """a4 holds a1's hidden commit for the first bundle, and the view change cannot hear a4. Without the prepare
    step a4 would decide there while the others decide in view 1; with it a4 cannot, since a2 is not prepared."""
    net, first, second = hidden_vote_attack(broadcast, seed, stall=False)
    assert first != second and any(d["kind"] == "two_headers" for _, _, d in net.logged("proof"))
    assert net.members["a4"].decided is None or net.members["a4"].decided[0] > 0
    assert all(net.members[m].decided and net.members[m].decided[0] >= 1 for m in ("a2", "a3"))
    assert len(net.bundles(liars=("a1",))) == 1


@pytest.mark.parametrize("broadcast", [False, True])
@pytest.mark.parametrize("seed", range(20))
def test_a_decision_hidden_from_the_view_change_is_carried(seed, broadcast):
    """As above, but a2 is prepared before it sees the second header, so a4 decides in view 0 alone. a2's
    certificate is among any 2f + 1 reports, or a4's is: the others decide the same bundle in view 1."""
    net, first, _ = hidden_vote_attack(broadcast, seed, stall=True)
    assert net.members["a4"].decided[:2] == (0, first)
    assert all(net.members[m].decided and net.members[m].decided[0] >= 1 for m in ("a2", "a3"))
    assert net.bundles(liars=("a1",)) == {first}
    assert any(d["carried"] for _, _, d in net.logged("new_view"))


@pytest.mark.parametrize("broadcast", [False, True])
@pytest.mark.parametrize("seed", range(60))
def test_a_decision_once_the_network_is_timely(seed, broadcast):
    """Without losses and with f members that lie, every honest member decides; with broadcast rankings also
    when a liar primary leaves out honest rankings (it is replaced)."""
    rng = random.Random(1000 + seed)
    f = 1 if seed % 2 else 2
    ids = [f"a{i}" for i in range(1, 3 * f + 2)]
    liars = rng.sample(ids, f)
    options = [dict(silent_primary=True), dict(forge_prepare=True), dict(favor=tuple(rng.sample(ids, 1))),
               dict(equivocate_to=tuple(rng.sample(ids, 2)), equivocate_omit=tuple(rng.sample(ids, 1))),
               dict(skip=("commit", "reply")), dict(skip=("output", "ranking", "prepare", "commit", "view_change",
                                                          "new_view", "reply", "pre_prepare"))]
    if broadcast:
        options.append(dict(omit=tuple(m for m in ids if m not in liars)[:f]))
    behaviors = {m: byz(m, **rng.choice(options)) for m in liars}
    net = Net(f=f, behaviors=behaviors, leader=rng.choice(ids), broadcast=broadcast,
              delay=lambda kind, s, r: rng.randint(1, 20_000)).run(until=60_000_000)
    honest = [m for m in ids if m not in liars]
    assert all(net.members[m].decided for m in honest), {m: net.members[m].evidence() for m in honest}
    assert len(net.bundles(liars=liars)) == 1 and net.accepted_at is not None


def test_the_new_primary_carries_a_prepared_bundle():
    # a1 equivocates; a2 and a3 get the main bundle, prepare and commit it, but a1 sends no commit,
    # so no one decides in view 0. The view change must carry the prepared bundle into view 1.
    behaviors = {"a1": byz("a1", equivocate_to=("a4",), equivocate_omit=("a2",), skip=("commit",))}
    slow_a4 = lambda kind, s, r: 5_000 if (kind, s) == ("prepare", "a4") else 1_000      # a2, a3 prepare first
    net = Net(behaviors=behaviors, delay=slow_a4).run()
    decided = [net.members[m].decided for m in ("a2", "a3", "a4")]
    assert len({d[1] for d in decided}) == 1 and {d[0] for d in decided} == {1}
    assert any(d["carried"] for _, _, d in net.logged("new_view"))
    assert best_certificate([]) is None
