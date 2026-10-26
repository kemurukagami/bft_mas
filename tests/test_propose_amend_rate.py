"""The CFT protocol, propose, amend, rate (DESIGN.md section 9.8), on a small deterministic network that these
tests control: every message takes `delay(kind, sender, receiver)` µs, or is lost when that returns None; a run,
a check and a ranking take fixed times. Members are a1 ... a(2f+1); a1 leads view 0, then a2, a3, ... ."""

from collections import Counter
import heapq
import random

import pytest

from bft_mas.simulation.propose_amend_rate import AnswerCollector, Context, Member, leaders, weighted_rank
from bft_mas.workloads import RESULT_POLICIES, canonical_bytes, digest

POLICY = RESULT_POLICIES["exact-output-v1"]
TIMING = {"leader_wait": 300_000, "ballot_wait": 100_000, "ranking_wait": 60_000, "store_wait": 50_000}


def text(word: str) -> str:
    return canonical_bytes({"answer": word}).decode()


def d_of(word: str) -> str:
    return POLICY.claim_digest(text(word).encode())


class Net:
    def __init__(self, f=1, answers=None, correct=("right",), delay=None, run_us=None, check_us=50_000,
                 rank_us=10_000, crashed_at=None, timing=None, leader="a1"):
        """`answers[m]` is what member m writes when it runs the task or writes a version; a check approves an
        output whose word is in `correct`; a ranking puts the member's own first, then correct words."""
        self.ids = tuple(f"a{i}" for i in range(1, 2 * f + 2))
        self.ctx = Context("t1", "att1", self.ids, leaders(self.ids, leader), f, POLICY)
        self.answers = answers or {m: "right" for m in self.ids}
        self.correct = set(correct)
        self.members = {m: Member(self.ctx, m, timing or TIMING) for m in self.ids}
        self.client = AnswerCollector(self.ctx)
        self.delay = delay or (lambda kind, s, r: 1_000)
        self.run_us = run_us or {}
        self.check_us, self.rank_us = check_us, rank_us
        self.crashed_at = crashed_at or {}
        self.queue, self.seq = [], 0
        self.sent = Counter()
        self.answers_at = []                       # (time, sender, digest) of every answer the client receives
        self.decided = {}
        self.journal = []
        self.runs = Counter()                      # member -> runs it made
        self.checks = Counter()
        for m in self.ids:
            self._push(0, m, "start", None)

    def _push(self, at, member, kind, data):
        self.seq += 1
        heapq.heappush(self.queue, (at, self.seq, member, kind, data))

    def _alive(self, member, now):
        return member not in self.crashed_at or now < self.crashed_at[member]

    def _word(self, value):
        return value["answer"] if isinstance(value, dict) else None

    def _act(self, now, member, actions):
        for action in actions:
            kind = action[0]
            if kind == "send":
                _, to, mtype, body = action
                self.sent[mtype] += 1
                d = self.delay(mtype, member, to)
                if d is not None:
                    self._push(now + d, to, "message", (member, mtype, body))
            elif kind == "reply":
                self.sent["reply"] += 1
                d = self.delay("reply", member, "client")
                if d is not None:
                    self._push(now + d, "client", "reply", (member, action[1]))
            elif kind == "timer":
                self._push(action[2], member, "timer", action[1])
            elif kind == "run":
                self.runs[member] += 1
                self._push(now + self.run_us.get(member, 100_000), member, "output", text(self.answers[member]))
            elif kind == "check":
                self.checks[member] += 1
                approve = self._word(action[2]) in self.correct
                version = None if approve else text(self.answers[member])
                self._push(now + self.check_us, member, "checked", (approve, version))
            elif kind == "rank":
                values, own = action[1], action[2]
                others = sorted((d for d in values if d != own),
                                key=lambda d: (self._word(values[d]) not in self.correct, digest([member, d])))
                order = ([own] if own in values else []) + others
                self._push(now + self.rank_us, member, "ranked", order)
            elif kind == "decided":
                self.decided[member] = action[1]
            elif kind == "log":
                self.journal.append((now, member, action[1], action[2]))

    def run(self, until=20_000_000):
        while self.queue:
            now, _, member, kind, data = heapq.heappop(self.queue)
            if now > until:
                break
            if member == "client":
                self.client.receive(now, data[0], data[1])
                self.answers_at.append((now, data[0], data[1]["answer"]["digest"]))
                continue
            if not self._alive(member, now):
                continue
            m = self.members[member]
            if kind == "start":
                actions = m.on_start(now)
            elif kind == "output":
                actions = m.on_output(now, data)
            elif kind == "checked":
                actions = m.on_checked(now, *data)
            elif kind == "ranked":
                actions = m.on_ranked(now, data)
            elif kind == "timer":
                actions = m.on_timer(now, data)
            else:
                actions = m.on_message(now, *data)
            self._act(now, member, actions)
        return self

    @property
    def answer(self):
        ok, result = self.client.accepted()
        return result if ok else None

    def events(self, name):
        return [(t, m, d) for t, m, e, d in self.journal if e == name]


# -- the normal case ----------------------------------------------------------------------------------------------

def test_vote_passes_with_f_approvals():
    net = Net(f=1).run()
    assert net.answer == d_of("right")
    assert net.client.how["how"] == "vote" and net.client.how["view"] == 0
    # only the leader runs the task; the followers check it
    assert net.runs == Counter({"a1": 1}) and net.checks == Counter({"a2": 1, "a3": 1})
    # 6n - 4 messages with the dispatch (n): ballot, reply, store, acknowledgement, decided notice per follower, and the reply
    assert sum(net.sent.values()) + 3 == 6 * 3 - 4
    assert set(net.decided) == set(net.ids)
    # the run, a hop, the check, a hop (the first approval), then the store and its acknowledgement, then the reply
    assert net.answers_at[0][0] == 100_000 + 1_000 + 50_000 + 1_000 + 2_000 + 1_000


def test_leader_moves_on_without_the_slower_follower():
    net = Net(f=1, delay=lambda kind, s, r: 200_000 if {s, r} == {"a1", "a3"} else 1_000,
              timing={**TIMING, "ballot_wait": 600_000, "store_wait": 600_000}).run()
    assert net.answer == d_of("right")
    store = net.events("store")
    assert store[0][0] < 200_000 + 100_000      # stored before a3's reply could have arrived


def test_rejections_lead_to_the_amendment_round_and_a_better_version_wins():
    # the leader writes a wrong answer; both followers reject and write the same right version
    net = Net(f=1, answers={"a1": "wrong", "a2": "right", "a3": "right"}).run()
    assert net.answer == d_of("right")
    assert net.client.how["how"] == "ranking"
    round_ = net.events("amendment_round")[0][2]
    assert set(round_["listed"]) == {d_of("wrong"), d_of("right")} and round_["rankers"] == ["a1", "a2", "a3"]
    # n^2 + 6n - 5 messages with the dispatch: versions go from each rejecting follower to every other member
    assert sum(net.sent.values()) + 3 == 3 * 3 + 6 * 3 - 5


def test_identical_versions_are_one_candidate_and_ties_go_to_more_authors():
    listed = ["x" * 64, "y" * 64]
    winner, scores = weighted_rank(listed, {"a1": ["x" * 64, "y" * 64], "a2": ["y" * 64, "x" * 64]},
                                   {"y" * 64: {"a2", "a3"}, "x" * 64: {"a1"}})
    assert scores == {"x" * 64: 3, "y" * 64: 3} and winner == "y" * 64      # a tie: y has two authors
    winner, _ = weighted_rank(listed, {"a1": ["x" * 64], "a2": []}, {})
    assert winner == "x" * 64                   # a version a ranking leaves out takes the place after its last


def test_one_approval_and_one_rejection_pass_at_f_1():
    net = Net(f=1, correct=("right",), answers={"a1": "right", "a2": "right", "a3": "right"},
              delay=lambda kind, s, r: 1_000).run()
    assert net.client.how["how"] == "vote"
    # a follower that would reject: make a3's check fail by marking the leader's word wrong for it only
    class Picky(Net):
        def _act(self, now, member, actions):
            if member == "a3":
                actions = [("check_reject",) + a[1:] if a[0] == "check" else a for a in actions]
                for a in actions:
                    if a[0] == "check_reject":
                        self.checks[member] += 1
                        self._push(now + self.check_us, member, "checked", (False, text("other")))
                actions = [a for a in actions if a[0] != "check_reject"]
            super()._act(now, member, actions)
    net = Picky(f=1).run()
    assert net.answer == d_of("right") and net.client.how["how"] == "vote"


def test_time_limit_without_rejection_takes_the_output_and_reports_silence():
    # both followers' replies are lost; the leader takes its own output at the ballot's time limit
    net = Net(f=1, delay=lambda kind, s, r: None if kind == "reply" and r != "client" else 1_000).run()
    assert net.answer == d_of("right")
    assert net.client.how["how"] == "time_limit" and net.client.how["silent"] == ["a2", "a3"]


def test_a_single_member_committee_answers_alone():
    net = Net(f=0).run()
    assert net.answer == d_of("right") and net.answers_at[0][0] == 100_000 + 1_000


def test_f_2_amendment_round():
    answers = {"a1": "wrong", "a2": "right", "a3": "right", "a4": "other", "a5": "right"}
    net = Net(f=2, answers=answers, correct=("right",)).run()
    assert net.answer == d_of("right") and net.client.how["how"] == "ranking"


# -- changes of leader --------------------------------------------------------------------------------------------

def test_a_leader_that_crashes_before_its_ballot_is_replaced():
    net = Net(f=1, crashed_at={"a1": 50_000}).run()
    assert net.answer == d_of("right")
    assert net.client.how["view"] == 1 and net.answers_at[0][1] == "a2"
    assert net.runs == Counter({"a1": 1, "a2": 1})        # the new leader runs the task itself (case c)
    took = net.events("took_over")[0]
    assert took[1] == "a2" and took[2]["stored"] == 0 and took[2]["ballots"] == 0


def test_a_leader_that_crashes_after_releasing_is_answered_again_with_the_same_answer():
    # DESIGN 9.8's example: A stores X at B, replies X to the client, and crashes before its decided notices arrive
    net = Net(f=1, delay=lambda kind, s, r: None if kind == "decided" else 1_000).run()
    digests = {d for _, _, d in net.answers_at}
    assert digests == {d_of("right")} and len(net.answers_at) == 2      # the same answer, twice
    assert not net.client.conflicts
    took = net.events("took_over")[0]
    assert took[2]["stored"] >= 1               # the new leader starts from the stored answer (case a)
    assert net.runs == Counter({"a1": 1})       # and runs nothing


def test_a_leader_that_crashes_after_its_ballot_is_voted_on_again_without_new_checks():
    # a1 sends its ballot and crashes before any reply arrives; a2 holds the ballot again (case b)
    net = Net(f=1, crashed_at={"a1": 100_500}).run()
    assert net.answer == d_of("right") and net.client.how["view"] == 1
    assert net.checks == Counter({"a2": 1, "a3": 1})      # replies are resent, not checked again
    took = net.events("took_over")[0]
    assert took[2]["ballots"] >= 1


def test_a_slow_leader_is_replaced_and_its_late_ballot_is_ignored():
    net = Net(f=1, run_us={"a1": 2_000_000}).run()
    assert net.answer == d_of("right")
    assert not net.client.conflicts and net.client.how["view"] == 1
    assert net.runs["a2"] == 1


# -- safety and liveness on random schedules ----------------------------------------------------------------------

@pytest.mark.parametrize("seed", range(150))
def test_random_schedules_give_one_answer(seed):
    rng = random.Random(seed)
    f = rng.choice((1, 1, 2))
    n = 2 * f + 1
    ids = [f"a{i}" for i in range(1, n + 1)]
    words = ["right", "wrong", "other"]
    answers = {m: rng.choice(words) for m in ids}
    lossy = rng.random() < 0.3
    delays = {}

    def delay(kind, s, r):
        if lossy and rng.random() < 0.05:
            return None
        key = (s, r)
        if key not in delays:
            delays[key] = rng.randint(500, 20_000)
        return delays[key] + rng.randint(0, 2_000)

    # up to f crashes, usually among the first leaders and while the protocol is still working
    pool = ids[:f + 1] if rng.random() < 0.6 else ids
    crashed = {m: rng.randint(0, 600_000) for m in rng.sample(pool, rng.randint(0, f))}
    timing = {"leader_wait": 300_000, "ballot_wait": 120_000, "ranking_wait": 70_000, "store_wait": 60_000}
    net = Net(f=f, answers=answers, correct=("right",), delay=delay, crashed_at=crashed, timing=timing,
              run_us={m: rng.randint(50_000, 150_000) for m in ids}).run()
    # one answer per task: every copy the client receives is the same
    assert not net.client.conflicts
    assert len({d for _, _, d in net.answers_at}) <= 1
    # members that decided decided the same answer as the client
    for outcome in net.decided.values():
        assert net.answer is None or outcome["answer"] == net.answer
    # with no lost messages and at most f crashes, an answer always comes
    if not lossy:
        assert net.answer is not None
