"""Propose, amend, rate: the CFT protocol of DESIGN.md section 9.8 (DEC-70 to DEC-73), for the simulator backend
`protocols-sim-v1` and the networked runtime's `protocols-net-v1` (DEC-97, DEC-98).

One member, the leader, runs the task; the others check its output instead of running the task. With `f`
follower approvals (`f + 1` counting the leader's own vote) the output is the answer. Otherwise every follower
that rejected writes its own version and sends it to every other member, and the leader and the members that
replied in time rank the versions; the version with the best weighted rank is the answer. An answer goes to
the client only once `f + 1` members hold it (the store), so the next member in a fixed order of leaders can
take over from a leader that crashed or is too slow, and the client never receives two different answers.
Members do not lie; at most `f` crash, the leader included.

A `Member` is a state machine independent of the engine, like `rank_pbft.Member`: each handler takes the time
and one input and returns actions for the engine to carry out. Nothing here reads a clock or draws a random
number. Its model calls (the run, a check, a ranking) are actions; the engine makes the call and reports the
result back.

Where the code settles what section 9.8 leaves open:
- Time limits are counted from the member's own events: a follower waits `leader_wait` for the first message
  of a view's leader (from the dispatch for view 0, from its takeover request for a later view), then
  `ballot_wait` after its ballot reply, `ranking_wait` after its ranking, and `store_wait` after its
  acknowledgement. Any message from the view's leader restarts the wait; when a wait ends without one, the
  member asks the next leader to take over. The settings include the hop the design adds to each limit.
- A member ranks as soon as it holds the ranking request, with the versions it holds; a listed version it
  lacks is placed last. With latencies that satisfy the triangle inequality, a version sent before the
  author's reply reaches every member no later than the leader's request does.
- A new leader that holds a ballot again (case b) votes with its own check of that output: its earlier reply if
  it checked the output before, else a new check. A ballot passes with `f + 1` approvals and goes to the
  amendment round with `f + 1` rejections, the leader's vote included either way.
- A version's authors, used to break ties in the weighted rank, are the members the leader knows wrote it:
  itself for its own output, and the sender of each version.
- The leader can store only a version whose text it holds, so the weighted rank is taken over those: a listed
  version whose text never reached the leader (its author crashed while sending it, or it was lost) cannot win.
"""

from collections import defaultdict
from dataclasses import dataclass

from bft_mas.workloads import _Policy

BACKEND = "protocols-sim-v1"
# Member-to-member message types (the answer to the client is the engine's `reply`).
MESSAGE_TYPES = ("ballot", "verdict", "version", "rank_request", "ranking", "store", "ack", "decided", "takeover")
TIMING_FIELDS = ("leader_wait", "ballot_wait", "ranking_wait", "store_wait")


@dataclass(frozen=True)
class Context:
    task_id: str
    attempt_id: str
    members: tuple[str, ...]        # sorted
    leaders: tuple[str, ...]        # the order of leaders: the planner's leader, then the others by ID
    f: int
    policy: _Policy

    @property
    def n(self) -> int:
        return len(self.members)

    @property
    def majority(self) -> int:
        return self.f + 1

    def leader(self, view: int) -> str:
        return self.leaders[view % len(self.leaders)]

    def stamp(self, kind: str, **fields) -> dict:
        return {"type": kind, "task": self.task_id, "attempt": self.attempt_id, **fields}

    def ours(self, obj, kind: str) -> bool:
        return (isinstance(obj, dict) and obj.get("type") == kind and obj.get("task") == self.task_id
                and obj.get("attempt") == self.attempt_id and type(obj.get("view")) is int and obj["view"] >= 0)


def leaders(members, leader: str) -> tuple[str, ...]:
    return (leader,) + tuple(sorted(m for m in members if m != leader))


def _is_digest(value) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def weighted_rank(listed, rankings: dict, authors: dict, weights: dict | None = None):
    """The answer of an amendment round (section 9.8). A version's score is the sum over the rankings of the
    ranker's weight times the version's place (1 is best); a version a ranking leaves out takes the place after
    the last it lists. The lowest score wins; a tie goes to the version that more members wrote, then to the
    smallest digest. Weights are equal until proficiency is measured (O19). Returns (winner, scores)."""
    scores = {d: 0 for d in listed}
    for ranker, order in sorted(rankings.items()):
        weight = 1 if weights is None else weights.get(ranker, 1)
        order = [d for d in dict.fromkeys(order) if d in scores]
        place = {d: i + 1 for i, d in enumerate(order)}
        for d in scores:
            scores[d] += weight * place.get(d, len(order) + 1)
    winner = min(scores, key=lambda d: (scores[d], -len(authors.get(d, ())), d))
    return winner, scores


class Member:
    """One committee member's protocol state. Handlers return a list of actions:

    ("send", member, type, body)      a message to another member
    ("reply", body)                   the answer, to the client
    ("timer", name, at_us)            call `on_timer(name)` at that time
    ("run",)                          run the task, then call `on_output(text)`
    ("check", raw, value)             check the leader's output (a model call), then call `on_checked(approve, version)`
    ("rank", {digest: value}, own)    rank versions (a model call), then call `on_ranked(order)`
    ("decided", outcome)              the member is done
    ("log", event, detail)            a journal entry
    """

    def __init__(self, ctx: Context, me: str, timing_us: dict):
        self.ctx, self.me, self.timing = ctx, me, timing_us   # TIMING_FIELDS, in µs
        self.actions = []
        self.stopped = False
        self.view = 0                     # the view whose leader this member follows
        self.floor = 0                    # it asked to move on: ballots, requests and stores of earlier views are ignored
        self.step = 0                     # rises with every sign of life from the leader and every new wait
        self.texts = {}                   # digest -> (raw text, validated value): outputs and versions it holds
        self.authors = defaultdict(set)   # digest -> members known to have written it
        self.own_output = None            # digest of its own run's output
        self.ballot = None                # (view, digest) of the latest ballot it received or sent
        self.replies = {}                 # output digest -> (approve, version digest or None): its checks, reused
        self.checking = None              # (view, output digest) of the check in progress
        self.ranking_for = None           # (view, listed digests) of the ranking in progress
        self.stored = None                # (view, digest): the answer it stored
        self.decided = None               # (view, digest, how)
        self.requests = defaultdict(dict) # view -> {member: takeover request}, as that view's leader
        self.asked = set()                # views it asked for
        self.lead = None                  # the view it leads: its phase, votes, rankings, acknowledgements

    # -- helpers ---------------------------------------------------------------------------------

    def _take(self) -> list:
        actions, self.actions = self.actions, []
        return actions

    def _send(self, member: str, kind: str, body: dict):
        self.actions.append(("send", member, kind, body))

    def _followers(self, view: int):
        return [m for m in self.ctx.members if m != self.ctx.leader(view)]

    def _log(self, event: str, **detail):
        self.actions.append(("log", event, detail))

    def _wait(self, now: int, view: int, limit: str):
        """Wait for the leader of `view`; any message from it, or a later wait, makes this one stale."""
        self.step += 1
        self.actions.append(("timer", f"wait:{view}:{self.step}", now + self.timing[limit]))

    def _hold(self, raw, author: str | None = None) -> str | None:
        """Validate a text under the task's result policy and keep it; returns its digest, or None if invalid."""
        if not isinstance(raw, str):
            return None
        d = self.ctx.policy.claim_digest(raw.encode())
        value, problem = self.ctx.policy.validate(raw.encode(), d)
        if problem is not None:
            self._log("text_rejected", reason=problem)
            return None
        self.texts.setdefault(d, (raw, value.value))
        if author is not None:
            self.authors[d].add(author)
        return d

    def _enter(self, view: int):
        """A message from the leader of `view` (at least this member's view): follow that view."""
        if view > self.view:
            self.view = view
        if self.lead is not None and self.lead["view"] < view:
            self.lead = None                      # it led an earlier view and has been replaced
        self.step += 1

    def _current(self, view: int, sender: str) -> bool:
        """Whether a ballot, request or store of `view` from `sender` is to be followed."""
        return sender == self.ctx.leader(view) and view >= self.floor and view >= self.view and self.decided is None

    # -- the start and the model calls -----------------------------------------------------------

    def on_start(self, now: int) -> list:
        """The dispatch has arrived."""
        if self.stopped:
            return []
        if self.ctx.leader(0) == self.me:
            self.lead = {"view": 0, "phase": "run"}
            self.actions.append(("run",))
        else:
            self._wait(now, 0, "leader_wait")
        return self._take()

    def on_output(self, now: int, text: str) -> list:
        """Its own run has finished with this raw output."""
        if self.stopped:
            return []
        d = self._hold(text, author=self.me)
        self.own_output = d
        self._log("output", digest=d)
        if d is not None and self.lead is not None and self.lead["phase"] == "run":
            self._start_ballot(now, d, True, None)
        return self._take()

    def on_checked(self, now: int, approve: bool, version: str | None = None) -> list:
        """Its check has finished: approve, or reject with its own version (raw text)."""
        if self.stopped or self.checking is None:
            return []
        view, d = self.checking
        self.checking = None
        vd = None if approve else self._hold(version, author=self.me)
        self.replies[d] = (bool(approve), vd)
        self._log("checked", view=view, output=d, approve=bool(approve), version=vd)
        if self.lead is not None and self.lead["view"] == view and self.lead["phase"] == "check":
            self._start_ballot(now, d, bool(approve), vd)       # a new leader's own vote (case b)
        elif self.ballot == (view, d) and self.view == view and self.decided is None:
            self._send_reply(now, view, d)
        return self._take()

    def on_ranked(self, now: int, order) -> list:
        """Its ranking has finished: `order` is the listed digests, best first."""
        if self.stopped or self.ranking_for is None:
            return []
        view, listed = self.ranking_for
        self.ranking_for = None
        order = [d for d in dict.fromkeys(order or []) if d in listed]
        self._log("ranked", view=view, order=order)
        lead = self.lead
        if lead is not None and lead["view"] == view and lead["phase"] == "ranking":
            lead["rankings"][self.me] = order
            self._maybe_rate(now)
        elif self.view == view and self.decided is None:
            self._send(self.ctx.leader(view), "ranking", {"ranking": self.ctx.stamp("ranking", view=view, order=order)})
            self._wait(now, view, "ranking_wait")
        return self._take()

    def on_message(self, now: int, sender: str, kind: str, body) -> list:
        """A protocol message; `sender` is the identity the transport authenticated."""
        if self.stopped or sender not in self.ctx.members or sender == self.me or not isinstance(body, dict):
            return []
        handler = getattr(self, "_on_" + kind, None)
        if handler is not None:
            handler(now, sender, body)
        return self._take()

    def on_timer(self, now: int, name: str) -> list:
        if self.stopped or self.decided is not None:
            return []
        kind, _, rest = name.partition(":")
        if kind == "wait":
            view, step = (int(x) for x in rest.split(":"))
            if step == self.step and view == self.view:
                self._log("wait_ended", view=view)
                self._ask(now, view + 1)
        elif kind == "ballot":
            lead = self.lead
            if lead is not None and lead["view"] == int(rest) and lead["phase"] == "ballot":
                rejected = any(not approve for approve, _ in lead["votes"].values())
                self._log("ballot_time_limit", view=lead["view"], rejected=rejected)
                if rejected:
                    self._amend(now)
                else:
                    self._answer(now, lead["output"], "time_limit")
        elif kind == "ranking":
            lead = self.lead
            if lead is not None and lead["view"] == int(rest) and lead["phase"] == "ranking":
                lead["due"] = True
                self._maybe_rate(now)
        return self._take()

    # -- the leader --------------------------------------------------------------------------------

    def _start_ballot(self, now: int, d: str, approve: bool, version: str | None):
        lead = self.lead
        view = lead["view"]
        lead.update(phase="ballot", output=d, votes={self.me: (approve, version)})
        self.ballot = (view, d)
        self.replies.setdefault(d, (approve, version))
        for m in self._followers(view):
            self._send(m, "ballot", {"ballot": self.ctx.stamp("ballot", view=view, output=self.texts[d][0])})
        if not approve and version is not None:
            self._send_version(view, version)
        self.actions.append(("timer", f"ballot:{view}", now + self.timing["ballot_wait"]))
        self._log("ballot", view=view, output=d)
        self._count(now)

    def _count(self, now: int):
        lead = self.lead
        approvals = sum(1 for approve, _ in lead["votes"].values() if approve)
        rejections = len(lead["votes"]) - approvals
        if approvals >= self.ctx.majority:
            self._answer(now, lead["output"], "vote")
        elif rejections >= self.ctx.majority:
            self._amend(now)

    def _on_verdict(self, now, sender, body):
        verdict = body.get("verdict")
        lead = self.lead
        if not (self.ctx.ours(verdict, "verdict") and lead is not None and verdict["view"] == lead["view"]):
            return
        if lead["phase"] != "ballot" or verdict.get("output") != lead["output"]:
            self._log("late_verdict", view=verdict["view"], member=sender)     # after the ballot's time limit
            return
        approve, vd = verdict.get("approve"), verdict.get("version")
        if type(approve) is not bool or (not approve and not _is_digest(vd)) or sender in lead["votes"]:
            return
        lead["votes"][sender] = (approve, None if approve else vd)
        if not approve:
            self.authors[vd].add(sender)
        self._count(now)

    def _amend(self, now: int):
        """The amendment round: the leader's output and every rejecting member's version are ranked."""
        lead = self.lead
        view = lead["view"]
        listed = [lead["output"]] + [vd for _, (approve, vd) in sorted(lead["votes"].items()) if not approve and vd]
        listed = list(dict.fromkeys(listed))
        rankers = sorted(lead["votes"])           # the leader and every member that replied in time
        lead.update(phase="ranking", listed=listed, rankers=rankers, rankings={}, due=False)
        for m in rankers:
            if m != self.me:
                self._send(m, "rank_request", {"request": self.ctx.stamp("rank_request", view=view, listed=listed)})
        self.actions.append(("timer", f"ranking:{view}", now + self.timing["ranking_wait"]))
        self._log("amendment_round", view=view, listed=listed, rankers=rankers)
        self._start_ranking(view, listed)

    def _on_ranking(self, now, sender, body):
        ranking = body.get("ranking")
        lead = self.lead
        if not (self.ctx.ours(ranking, "ranking") and lead is not None and lead["phase"] == "ranking"
                and ranking["view"] == lead["view"] and sender in lead["rankers"] and sender not in lead["rankings"]
                and isinstance(ranking.get("order"), list)):
            return
        lead["rankings"][sender] = [d for d in dict.fromkeys(ranking["order"]) if d in lead["listed"]]
        self._maybe_rate(now)

    def _maybe_rate(self, now: int):
        lead = self.lead
        if self.me not in lead["rankings"]:
            return                                 # the leader's own ranking is always among them
        if len(lead["rankings"]) < len(lead["rankers"]) and not lead["due"]:
            return
        # The leader can store only a version whose text it holds; one that never reached it cannot win.
        held = [d for d in lead["listed"] if d in self.texts]
        winner, scores = weighted_rank(held, lead["rankings"], self.authors)
        self._log("rated", view=lead["view"], scores=scores, rankings=sorted(lead["rankings"]),
                  missing=[d for d in lead["listed"] if d not in self.texts])
        self._answer(now, winner, "ranking")

    def _answer(self, now: int, d: str, how: str):
        lead = self.lead
        votes = lead.get("votes", {})
        lead["approvals"] = sorted(m for m, (approve, _) in votes.items() if approve and m != self.me)
        lead["silent"] = sorted(m for m in self._followers(lead["view"]) if m not in votes) if votes else []
        self._store(now, d, how)

    def _store(self, now: int, d: str, how: str):
        lead = self.lead
        view = lead["view"]
        lead.update(phase="store", answer=d, acks={self.me}, how=how)
        self.stored = (view, d)
        for m in self._followers(view):
            self._send(m, "store", {"store": self.ctx.stamp("store", view=view, answer=self.texts[d][0])})
        self._log("store", view=view, answer=d, how=how)
        self._maybe_release(now)

    def _on_ack(self, now, sender, body):
        ack = body.get("ack")
        lead = self.lead
        if (self.ctx.ours(ack, "ack") and lead is not None and lead["phase"] == "store" and ack["view"] == lead["view"]
                and ack.get("answer") == lead["answer"]):
            lead["acks"].add(sender)
            self._maybe_release(now)

    def _maybe_release(self, now: int):
        lead = self.lead
        if len(lead["acks"]) < self.ctx.majority:
            return
        view, d, how = lead["view"], lead["answer"], lead["how"]
        lead["phase"] = "done"
        raw = self.texts[d][0]
        answer = self.ctx.stamp("answer", view=view, digest=d, how=how, approvals=lead.get("approvals", []),
                                silent=lead.get("silent", []))
        self.actions.append(("reply", {"answer": answer, "output": raw}))
        for m in self._followers(view):
            self._send(m, "decided", {"decided": self.ctx.stamp("decided", view=view, answer=raw)})
        self._decide(view, d, how)

    def _decide(self, view: int, d: str, how: str):
        self.decided = (view, d, how)
        self.actions.append(("decided", {"view": view, "answer": d, "how": how}))
        self._log("decided", view=view, answer=d, how=how)

    # -- change of leader --------------------------------------------------------------------------

    def _ask(self, now: int, view: int):
        """A wait has ended: ask the leader of `view` to take over, and from now on ignore earlier views."""
        if view in self.asked:
            return
        self.asked.add(view)
        self.floor = max(self.floor, view)
        self.view = max(self.view, view)
        if self.lead is not None and self.lead["view"] < view:
            self.lead = None
        stored = None if self.stored is None else {"view": self.stored[0], "answer": self.texts[self.stored[1]][0]}
        ballot = reply = None
        if self.ballot is not None:
            bv, bd = self.ballot
            ballot = {"view": bv, "output": self.texts[bd][0]}
            if bd in self.replies:
                approve, vd = self.replies[bd]
                reply = {"approve": approve, "version": None if vd is None else self.texts[vd][0]}
        request = self.ctx.stamp("takeover", view=view, stored=stored, ballot=ballot, reply=reply)
        target = self.ctx.leader(view)
        self._log("takeover_requested", view=view, leader=target)
        self._wait(now, view, "leader_wait")
        if target == self.me:
            self._note_request(now, self.me, request)
        else:
            self._send(target, "takeover", {"request": request})

    def _on_takeover(self, now, sender, body):
        request = body.get("request")
        if self.ctx.ours(request, "takeover") and self.ctx.leader(request["view"]) == self.me:
            self._note_request(now, sender, request)

    def _note_request(self, now: int, sender: str, request: dict):
        view = request["view"]
        if sender in self.requests[view] or self.decided is not None:
            return
        self.requests[view][sender] = request
        # It takes over once a majority asked, its own request (made when its own wait ended) among them.
        if (self.me in self.requests[view] and len(self.requests[view]) >= self.ctx.majority and self.view == view
                and (self.lead is None or self.lead["view"] < view)):
            self._take_over(now, view)

    def _take_over(self, now: int, view: int):
        requests = self.requests[view]
        self.lead = {"view": view, "phase": None}
        self.step += 1
        stored = [r["stored"] for r in requests.values() if isinstance(r.get("stored"), dict)]
        ballots = [r["ballot"] for r in requests.values() if isinstance(r.get("ballot"), dict)]
        self._log("took_over", view=view, requests=sorted(requests), stored=len(stored), ballots=len(ballots))
        if stored:                                 # (a) the answer stored in the highest view
            best = max(stored, key=lambda s: (s.get("view", -1) if type(s.get("view")) is int else -1))
            d = self._hold(best.get("answer"))
            if d is not None:
                self._store(now, d, "stored")
                return
        if ballots:                                # (b) the latest ballot's output, to a vote again
            best = max(ballots, key=lambda b: (b.get("view", -1) if type(b.get("view")) is int else -1))
            d = self._hold(best.get("output"))
            if d is not None:
                if d in self.replies:
                    approve, vd = self.replies[d]
                    self._start_ballot(now, d, approve, vd)
                else:
                    self.lead["phase"] = "check"
                    self.checking = (view, d)
                    self.actions.append(("check", self.texts[d][0], self.texts[d][1]))
                return
        if self.own_output is not None:            # (c) run the task; an earlier run of its own is reused
            self._start_ballot(now, self.own_output, True, None)
        else:
            self.lead["phase"] = "run"
            self.actions.append(("run",))

    # -- the followers -----------------------------------------------------------------------------

    def _on_ballot(self, now, sender, body):
        ballot = body.get("ballot")
        if not (self.ctx.ours(ballot, "ballot") and self._current(ballot["view"], sender)):
            return
        view = ballot["view"]
        d = self._hold(ballot.get("output"))
        if d is None:
            return
        self._enter(view)
        self.ballot = (view, d)
        if d in self.replies:                      # it checked this output before: no new model call
            self._send_reply(now, view, d)
        else:
            self.checking = (view, d)
            self.actions.append(("check", self.texts[d][0], self.texts[d][1]))

    def _send_reply(self, now: int, view: int, d: str):
        approve, vd = self.replies[d]
        self._send(self.ctx.leader(view), "verdict",
                   {"verdict": self.ctx.stamp("verdict", view=view, output=d, approve=approve, version=vd)})
        if not approve and vd is not None:
            self._send_version(view, vd)
        self._wait(now, view, "ballot_wait")

    def _send_version(self, view: int, vd: str):
        for m in self.ctx.members:
            if m != self.me:
                self._send(m, "version", {"version": self.ctx.stamp("version", view=view), "text": self.texts[vd][0]})

    def _on_version(self, now, sender, body):
        if self.ctx.ours(body.get("version"), "version"):
            self._hold(body.get("text"), author=sender)

    def _on_rank_request(self, now, sender, body):
        request = body.get("request")
        if not (self.ctx.ours(request, "rank_request") and self._current(request["view"], sender)
                and isinstance(request.get("listed"), list) and all(_is_digest(d) for d in request["listed"])):
            return
        self._enter(request["view"])
        self._start_ranking(request["view"], list(dict.fromkeys(request["listed"])))

    def _start_ranking(self, view: int, listed: list):
        own = next((d for d in listed if self.me in self.authors.get(d, ())), None)
        if own is None and self.ballot is not None and self.ballot[1] in listed:
            own = self.ballot[1]                   # it approved the output, or wrote no version
        values = {d: self.texts[d][1] for d in listed if d in self.texts}
        self.ranking_for = (view, listed)
        self.actions.append(("rank", values, own))

    def _on_store(self, now, sender, body):
        store = body.get("store")
        if not (self.ctx.ours(store, "store") and self._current(store["view"], sender)):
            return
        view = store["view"]
        d = self._hold(store.get("answer"))
        if d is None:
            return
        self._enter(view)
        self.stored = (view, d)
        self._send(sender, "ack", {"ack": self.ctx.stamp("ack", view=view, answer=d)})
        self._wait(now, view, "store_wait")

    def _on_decided(self, now, sender, body):
        decided = body.get("decided")
        if not (self.ctx.ours(decided, "decided") and sender == self.ctx.leader(decided["view"])) or self.decided:
            return
        d = self._hold(decided.get("answer"))
        if d is not None:
            self.stored = (decided["view"], d)
            self._decide(decided["view"], d, "notice")

    def stop(self):
        self.stopped = True

    def evidence(self) -> dict:
        decided = None if self.decided is None else {"view": self.decided[0], "answer": self.decided[1],
                                                     "how": self.decided[2]}
        return {"view": self.view, "asked": sorted(self.asked), "decided": decided,
                "led": None if self.lead is None else self.lead["view"],
                "checked": len(self.replies), "stored": None if self.stored is None else self.stored[0]}


# -- the client ----------------------------------------------------------------------------------

class AnswerCollector:
    """The client's side: it keeps the first answer, from any member, whose text matches its digest. Every copy
    is the same answer (section 9.8); a copy that differs is recorded as a conflict, which would be a bug.
    `outputs`, `quorum`, `first_vote_at`, and `evidence()` match the other collectors', for the report."""

    threshold = 1

    def __init__(self, ctx: Context):
        self.ctx = ctx
        self.first = None                          # (digest, sender, time)
        self.outputs = {}                          # digest -> (sender, value)
        self.first_vote_at = None
        self.quorum = None
        self.rejected = []
        self.duplicates = 0
        self.conflicts = []
        self.heard_from = set()
        self.how = None

    def receive(self, now: int, sender: str, body) -> str:
        self.heard_from.add(sender)
        answer = body.get("answer") if isinstance(body, dict) else None
        text = body.get("output") if isinstance(body, dict) else None
        if sender not in self.ctx.members:
            reason = "UNKNOWN_SENDER"
        elif not (self.ctx.ours(answer, "answer") and _is_digest(answer.get("digest")) and isinstance(text, str)):
            reason = "MALFORMED_ANSWER"
        else:
            value, problem = self.ctx.policy.validate(text.encode(), answer["digest"])
            reason = "MALFORMED_ANSWER" if problem is not None else None
        if reason is not None:
            self.rejected.append((now, sender, reason))
            return reason
        d = answer["digest"]
        if self.first is None:
            self.first = (d, sender, now)
            self.first_vote_at = now
            self.outputs[d] = (sender, value.value)
            self.how = {k: answer.get(k) for k in ("view", "how", "approvals", "silent")}
            return "ANSWER"
        if self.first[0] == d:
            self.duplicates += 1
            return "DUPLICATE"
        self.conflicts.append((now, sender, d))
        return "CONFLICT"

    def accepted(self):
        return (True, self.first[0]) if self.first is not None else (False, None)

    def evidence(self) -> dict:
        return {
            "threshold": 1,
            "first": None if self.first is None else {"answer": self.first[0], "from": self.first[1], "at_us": self.first[2],
                                                      **(self.how or {})},
            "silent_members": sorted(set(self.ctx.members) - self.heard_from),
            "rejected": [{"at_us": t, "sender": s, "reason": r} for t, s, r in self.rejected],
            "duplicates": self.duplicates,
            "conflicts": [{"at_us": t, "member": m, "answer": d} for t, m, d in self.conflicts],
            "quorum": None if self.quorum is None else {"result": self.quorum[0], "at_us": self.quorum[1]},
        }
