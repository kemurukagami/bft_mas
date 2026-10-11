"""Central result collector, `central-sim-v1` (archive/docs/MILESTONE_2_PLAN.md section 4; DECISIONS DEC-34, DEC-36).

It counts matching results from distinct members. Results match when the result policy gives
them the same agreement key (DEC-38); for exact policies the key is the output's digest. It is a
simulation backend, not a distributed consensus protocol: the Paxos and PBFT messages the planner
prices are not sent.
"""

from collections import Counter
from dataclasses import dataclass, field

from bft_mas.domain import Mode
from bft_mas.runtime import threshold
from bft_mas.workloads import _Policy

CONTEXT = ("task_id", "task_version", "attempt_id", "epoch", "input_digest", "result_policy", "agreement_backend")


def _same(a, b) -> bool:
    """Type-strict equality, so that true never matches 1."""
    return type(a) is type(b) and a == b


@dataclass
class Collector:
    task_id: str
    context: dict                       # the expected value of every CONTEXT field
    members: tuple[str, ...]
    mode: Mode
    f: int
    policy: _Policy
    payload: dict | None = None                        # the task input, for policies that need it (tests)
    votes: dict = field(default_factory=dict)          # member -> agreement key of its first valid result
    outputs: dict = field(default_factory=dict)        # key -> (member, digest, canonical output) first voted
    first_vote_at: int | None = None
    quorum: tuple[str, int] | None = None              # (key, time) selected for processing; immutable
    rejected: list = field(default_factory=list)       # (time, sender, reason)
    duplicates: int = 0
    equivocations: list = field(default_factory=list)  # (time, member, conflicting key)
    heard_from: set = field(default_factory=set)       # authenticated senders of any result

    @property
    def threshold(self) -> int:
        return threshold(self.mode, self.f)

    def receive(self, now: int, sender: str, body: dict) -> str:
        """Record one result message. `sender` is the authenticated identity supplied by the
        simulator; everything in `body` is untrusted. Returns what the message counted as."""
        self.heard_from.add(sender)
        reason = self._check(sender, body)
        if reason is None:
            output, reason = self.policy.validate(body["output"].encode(), body.get("output_digest"), self.payload)
        if reason is not None:
            self.rejected.append((now, sender, reason))
            return reason
        fixed = self.votes.get(sender)
        if fixed == output.key:
            self.duplicates += 1
            return "DUPLICATE"
        if fixed is not None:
            self.equivocations.append((now, sender, output.key))
            return "EQUIVOCATION"
        self.votes[sender] = output.key
        self.outputs.setdefault(output.key, (sender, output.digest, output.value))
        if self.first_vote_at is None:
            self.first_vote_at = now
        return "VOTE"

    def _check(self, sender, body) -> str | None:
        if sender not in self.members:
            return "UNKNOWN_SENDER"
        if not isinstance(body, dict) or not isinstance(body.get("output"), str):
            return "MALFORMED_MESSAGE"
        if not _same(body.get("sender"), sender):
            return "SPOOFED_SENDER"           # a claimed identity cannot grant another member's vote
        for name in CONTEXT:
            if not _same(body.get(name), self.context[name]):
                return f"WRONG_CONTEXT:{name}"
        return None

    def counts(self) -> Counter:
        return Counter(self.votes.values())

    def status(self) -> str:
        """QUORUM once a value reaches the threshold, IMPOSSIBLE as soon as the members without a
        fixed vote cannot bring any value to it (DEC-36), otherwise PENDING."""
        if self.quorum is not None:
            return "QUORUM"
        counts = self.counts()
        best = max(counts.values(), default=0)
        if best >= self.threshold:
            return "QUORUM"
        if best + len(self.members) - len(self.votes) < self.threshold:
            return "IMPOSSIBLE"
        return "PENDING"

    def select_quorum(self, now: int) -> str:
        key, _ = max(self.counts().items(), key=lambda item: (item[1], item[0]))
        self.quorum = (key, now)
        return key

    def evidence(self) -> dict:
        return {
            "threshold": self.threshold,
            "votes": dict(sorted(self.votes.items())),
            "vote_counts": dict(sorted(self.counts().items())),
            "silent_members": sorted(set(self.members) - self.heard_from),
            "members_without_valid_vote": sorted(set(self.members) - set(self.votes)),
            "rejected": [{"at_us": t, "sender": s, "reason": r} for t, s, r in self.rejected],
            "duplicates": self.duplicates,
            "equivocations": [{"at_us": t, "member": m, "key": k} for t, m, k in self.equivocations],
            "quorum": None if self.quorum is None else {"key": self.quorum[0], "at_us": self.quorum[1]},
        }
