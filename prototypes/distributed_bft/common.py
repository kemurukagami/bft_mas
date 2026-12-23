"""Shared by the node and the orchestrator: the replayed workload, the replay adapter, the timing hooks, and the rule
recomputed from the recorded rankings. The package is used as it is; everything here attaches from outside."""
import asyncio
from collections import Counter
import json
from pathlib import Path
import time

import bft_mas.network.crypto as crypto
import bft_mas.network.transport as transport
import bft_mas.protocols.bft as bft
import bft_mas.workloads as workloads
from bft_mas.domain import InputError

EXECUTOR = "replay-text-v1"


def load_problems(path):
    data = json.loads(Path(path).read_text())
    return {p["pid"]: p for p in data["problems"]}


class ReplayText:
    """The task is the ID of a recorded problem. A member's output is its recorded answer."""
    name, category = EXECUTOR, "math"
    policies = frozenset({"exact-output-v1"})

    def __init__(self, problems):
        self.problems = problems

    def check_input(self, payload, path):
        if not isinstance(payload, dict) or set(payload) != {"problem"} or payload["problem"] not in self.problems:
            raise InputError(path, 'expected {"problem": ID} with an ID in problems.json')
        return payload

    def execute(self, payload, agent_id=""):
        return {"text": next((s["text"] for s in self.problems[payload["problem"]]["seats"] if s["correct"]), "")}

    def correct(self, value, payload):
        return any(s["correct"] and s["digest"] == workloads.digest(value)
                   for s in self.problems[payload["problem"]]["seats"])


def register(problems):
    workloads.EXECUTORS[EXECUTOR] = ReplayText(problems)


class ReplayAdapter:
    """A member's recorded answer and ranking; with `model_time`, after modeled times
    (each call's recorded token counts on E1's published H100 profile; E1 recorded batch times only, not per call)."""
    name = "replay"

    def __init__(self, problems, seat, model_time=False):
        self.problems, self.seat, self.model_time = problems, seat, model_time

    def _seat(self, job):
        return self.problems[job.payload["problem"]]["seats"][self.seat]

    async def execute(self, job):
        seat = self._seat(job)
        if self.model_time:
            await asyncio.sleep(seat["run_ms"] / 1000)
        return workloads.canonical_bytes({"text": seat["text"]}).decode()

    async def rank(self, job, own, values):
        seat = self._seat(job)
        if self.model_time:
            await asyncio.sleep(seat["ranking_ms"] / 1000)
        return [d for d in seat["order"] if d in values]

    async def check(self, job, value):
        raise NotImplementedError("BFT only")


def recorded_decision(problem):
    """The rule on the four recorded rankings: ({best digests}, {digest: score}). A tie is broken by a hash that
    covers the run's signatures, so it can fall either way; any best digest is a right decision."""
    orders = [s["order"] for s in problem["seats"]]
    listed = Counter(d for o in orders for d in o)
    candidates = sorted(d for d, k in listed.items() if k >= 2)
    scores = {}
    for d in candidates:
        places = []
        for o in orders:
            kept = [x for x in o if x in candidates]
            places.append(kept.index(d) + 1 if d in kept else len(kept) + 1)
        scores[d] = sorted(places)[len(places) // 2]
    best = min(scores.values(), default=None)
    return {d for d, s in scores.items() if s == best}, scores


# -- timing ----------------------------------------------------------------------------------------

class Profile:
    """CPU-side time by operation. `self_us` leaves out the operations called inside it, so the parts add up; the
    event loop has one thread and no hooked function awaits, so a stack is enough. Kept per attempt."""

    def __init__(self):
        self.stack, self.pending, self.attempt, self.by_attempt = [], [], None, {}
        self.messages = []

    def wrap(self, owner, attr, name):
        original, profile = getattr(owner, attr), self

        def hooked(*args, **kwargs):
            profile.stack.append(0)
            start = time.perf_counter_ns()
            try:
                return original(*args, **kwargs)
            finally:
                took = time.perf_counter_ns() - start
                inner = profile.stack.pop()
                if profile.stack:
                    profile.stack[-1] += took
                profile.pending.append((name(args) if callable(name) else name, took, took - inner))
                if not profile.stack:
                    profile._flush()
        setattr(owner, attr, hooked)

    def _flush(self):
        table = self.by_attempt.setdefault(self.attempt, {})
        for name, took, own in self.pending:
            row = table.setdefault(name, [0, 0, 0])
            row[0] += 1
            row[1] += took
            row[2] += own
        self.pending, self.attempt = [], None

    def table(self, attempt):
        return {name: {"calls": c, "total_us": round(t / 1000, 1), "self_us": round(s / 1000, 1)}
                for name, (c, t, s) in sorted(self.by_attempt.get(attempt, {}).items())}

    def install(self):
        record = lambda obj: obj.get("type", "?") if isinstance(obj, dict) else "?"
        self.wrap(crypto.PrivateKey, "sign",
                  lambda a: "sign envelope" if a[1] == crypto.ENVELOPE else f"sign {record(a[2])}")
        kind = lambda a: "verify envelope" if a[1] == crypto.ENVELOPE else f"verify {record(a[2])}"
        self.wrap(crypto, "verify", kind)                # records: called by PublicKeys on a cache miss only
        self.wrap(transport, "verify", kind)             # envelopes
        self.wrap(crypto.PublicKeys, "verify", "record check (cache lookup)")
        self.wrap(bft, "digest", "bundle digest")
        self.wrap(bft, "rule", "aggregation rule")
        self.wrap(bft, "valid_bundle", "bundle check")
        self.wrap(bft, "valid_ranking", "ranking check")
        self.wrap(workloads._Policy, "validate", "output validation and digest")
        self.wrap(workloads._Policy, "claim_digest", "output digest")
        self.wrap(transport, "strict_loads", "decode frame")
        self.wrap(transport.Transport, "receive", "receive, other")
        self.wrap(transport.Transport, "send", "send, other (encode)")
        for cls, names in ((bft.Member, ("on_message", "on_output", "on_ranked", "on_timer")),
                           (bft.ReplyCollector, ("receive",))):
            for name in names:
                self.wrap(cls, name, "protocol logic" if cls is bft.Member else "reply collector")
        self._hook_messages()

    def _hook_messages(self):
        profile, receive, send = self, transport.Transport.receive, transport.Transport.send

        def receive_hook(tr, raw):
            at = time.time_ns()
            deliver = tr.deliver

            def noted(sender, e):
                profile.attempt = e["attempt"]
                profile.messages.append({"dir": "in", "at_ns": at, "peer": sender, "boot": e["boot"], "seq": e["seq"],
                                         "type": e["type"], "bytes": len(raw), "attempt": e["attempt"]})
                return deliver(sender, e)
            tr.deliver = noted
            try:
                return receive(tr, raw)
            finally:
                tr.deliver = deliver

        def send_hook(tr, to, type_, task, attempt, body):
            profile.attempt = attempt
            before = tr.bytes["sent"][type_]
            result = send(tr, to, type_, task, attempt, body)
            profile.messages.append({"dir": "out", "at_ns": time.time_ns(), "peer": to, "boot": tr.boot,
                                     "seq": tr._seq[to], "type": type_, "bytes": tr.bytes["sent"][type_] - before,
                                     "attempt": attempt})
            profile.attempt = attempt
            return result

        # A member's own handlers also say which attempt they worked for.
        for name in ("on_output", "on_ranked", "on_timer", "on_message"):
            inner = getattr(bft.Member, name)

            def member_hook(m, *args, _inner=inner, **kwargs):
                profile.attempt = m.ctx.attempt_id
                return _inner(m, *args, **kwargs)
            setattr(bft.Member, name, member_hook)
        transport.Transport.receive, transport.Transport.send = receive_hook, send_hook
