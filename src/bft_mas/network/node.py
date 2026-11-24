"""One agent's node in the networked runtime (DECISIONS DEC-93): a long-running process that serves
the tasks the orchestrator dispatches to its agent.

For each request it runs the task through its adapter. Under `central-net-v1` it then sends the
result to the orchestrator's collector and a completion notice. Under `rank-pbft-net-v1` it hosts
the member's state machine of DESIGN.md section 9.7 (`protocols/bft.Member`, the same code
the simulator runs) and carries out its actions: messages to the other members and the reply to the
client over the transport, timers on the event loop, and the ranking run through the adapter. The
member signs with the node's Ed25519 key and checks the other members' signatures with their
public keys from the deployment.

Everything happens on one event loop, so state is never shared between threads; the adapter's
calls run off the loop and report back to it. Times in the journal are microseconds since the
node started. Nothing is durable: a restarted node has forgotten its tasks.
"""

import asyncio
from collections import Counter, OrderedDict, defaultdict
from dataclasses import dataclass, field
import time

from bft_mas.domain import InputError
from bft_mas.network.adapters import Job
from bft_mas.network.crypto import Ed25519Signer, PrivateKey, PublicKeys
from bft_mas.network.records import (
    BACKENDS, CENTRAL_BACKEND, ORCHESTRATOR, PROTOCOLS_BACKEND, RANK_PBFT_BACKEND, Deployment, agent_party,
)
from bft_mas.network.transport import Transport
from bft_mas.protocols import bft_rank_broadcast, cft as par
from bft_mas.protocols.bft import Context, Member
from bft_mas.simulation.records import PROTOCOL_TYPES
from bft_mas.workloads import EXECUTORS, RESULT_POLICIES, digest

MEMBER_TYPES = frozenset(t for t in PROTOCOL_TYPES if t != "reply")
REQUEST_FIELDS = frozenset({"task_id", "task_version", "attempt_id", "epoch", "member", "input_ref", "input_digest",
                            "executor", "result_policy", "agreement_backend", "payload", "quoted_execution_ms",
                            "issued_at_ms", "stop_in_ms"})
PROTOCOL_FIELDS = frozenset({"committee", "primaries", "f", "timing"})       # rank, then agree
CFT_FIELDS = frozenset({"committee", "leaders", "f", "timing"})             # propose, amend, rate
TIMING_FIELDS = ("output_wait_ms", "ranking_wait_ms", "view_timeout_ms")
BROADCAST_FIELDS = ("ranking_deadline_ms", "ranking_margin_ms")                   # with rankings to every member
CFT_TIMING_FIELDS = ("leader_wait_ms", "ballot_wait_ms", "ranking_wait_ms", "store_wait_ms")
CONTEXT = ("task_id", "task_version", "attempt_id", "epoch", "input_digest", "result_policy", "agreement_backend")
MAX_CLOCK_SKEW_MS = 5_000          # how far the orchestrator's clock may be from the node's
MAX_PENDING = 10_000               # protocol messages held for attempts whose request has not arrived
MAX_PENDING_PER_SENDER = 1_000     # so that one member cannot crowd out the others
PENDING_TTL_S = 60.0
MAX_FINISHED = 100_000             # attempts remembered after they end, to ignore late and repeated messages
MAX_JOURNAL = 100_000


def _int(value, minimum=0) -> bool:
    return type(value) is int and value >= minimum


@dataclass
class _Attempt:
    request: dict
    job: Job
    state: str = "RUNNING"                  # RUNNING, FINISHED, or STOPPED
    member: Member | par.Member | None = None
    kind: str = "central"                   # central, bft, or cft
    completion: dict | None = None
    handles: list = field(default_factory=list)
    tasks: list = field(default_factory=list)

    @property
    def task_id(self) -> str:
        return self.request["task_id"]

    @property
    def attempt_id(self) -> str:
        return self.request["attempt_id"]


class Node:
    def __init__(self, agent_id: str, key: PrivateKey, deployment: Deployment, adapter, behavior=None, sink=None):
        """`behavior` scripts lies for tests (a `simulation.records.Byzantine`); `sink(entry)`, if given,
        receives every journal entry as it is written."""
        self.agent_id, self.party = agent_id, agent_party(agent_id)
        self.deployment, self.adapter, self.behavior, self.sink = deployment, adapter, behavior, sink
        self.signer = Ed25519Signer(agent_id, key)
        self.transport = Transport(self.party, key, deployment.parties, self._deliver, self._transport_log)
        self.attempts: dict[str, _Attempt] = {}
        self.pending: dict[str, list] = defaultdict(list)       # attempt -> [(time, sender, envelope)]
        self.pending_count = 0
        self.pending_from = Counter()                           # sender -> messages held
        self.finished: OrderedDict[str, None] = OrderedDict()
        self.journal: list[dict] = []
        self._t0 = time.monotonic()

    # -- clock and journal -----------------------------------------------------------------------

    def now(self) -> int:
        return int((time.monotonic() - self._t0) * 1_000_000)

    def log(self, event: str, task_id: str | None = None, attempt_id: str | None = None, **detail):
        entry = {"at_us": self.now(), "event": event, "task_id": task_id, "attempt_id": attempt_id}
        if detail:
            entry["detail"] = detail
        if len(self.journal) < MAX_JOURNAL:
            self.journal.append(entry)
        if self.sink is not None:
            self.sink(entry)

    def _transport_log(self, event: str, **detail):
        self.log(event, **detail)

    # -- lifecycle -------------------------------------------------------------------------------

    async def start(self, host: str | None = None, port: int | None = None) -> int:
        """Listen at the deployment's address, or at `host`/`port` (port 0 picks a free one)."""
        endpoint = self.deployment.parties[self.party]
        bound = await self.transport.listen(endpoint.host if host is None else host,
                                            endpoint.port if port is None else port)
        self.log("listening", port=bound, adapter=self.adapter.name)
        return bound

    async def stop(self):
        for attempt_id in list(self.attempts):
            self._finish(attempt_id, "NODE_STOPPED")
        await self.transport.close()
        self.log("stopped")

    # -- inbound ---------------------------------------------------------------------------------

    def _deliver(self, sender: str, envelope: dict):
        kind = envelope["type"]
        if sender == ORCHESTRATOR and kind == "request":
            self._on_request(envelope)
        elif sender == ORCHESTRATOR and kind == "cancel":
            self._on_cancel(envelope)
        elif sender != ORCHESTRATOR and kind in MEMBER_TYPES:
            self._on_protocol(sender.partition(":")[2], envelope)
        else:
            self.log("message_ignored", envelope["task"], envelope["attempt"], sender=sender, type=kind,
                     reason="UNEXPECTED_TYPE")

    def _request_problem(self, envelope: dict) -> str | None:
        """Why a request cannot be served, or None. The orchestrator is trusted (DEC-52), so these
        checks guard against version mismatches and mistakes, not against lies."""
        body = envelope["body"]
        kind = "bft" if "primaries" in body else "cft" if "leaders" in body else "central"
        extra = {"bft": PROTOCOL_FIELDS, "cft": CFT_FIELDS, "central": frozenset()}[kind]
        if set(body) != REQUEST_FIELDS | extra:
            return "MALFORMED"
        if body["member"] != self.agent_id:
            return "WRONG_MEMBER"
        if (not isinstance(body["task_id"], str) or body["task_id"] != envelope["task"]
                or not isinstance(body["attempt_id"], str) or body["attempt_id"] != envelope["attempt"]):
            return "MALFORMED"
        if not all(_int(body[k]) for k in ("task_version", "epoch", "quoted_execution_ms", "issued_at_ms", "stop_in_ms")):
            return "MALFORMED"
        if not all(isinstance(body[k], str) for k in ("input_ref", "input_digest", "executor", "result_policy",
                                                      "agreement_backend")):
            return "MALFORMED"
        executor = EXECUTORS.get(body["executor"])
        if executor is None or body["result_policy"] not in executor.policies or body["result_policy"] not in RESULT_POLICIES:
            return "UNSUPPORTED_WORKLOAD"
        allowed = {"bft": (RANK_PBFT_BACKEND, PROTOCOLS_BACKEND), "cft": (PROTOCOLS_BACKEND,),
                   "central": (CENTRAL_BACKEND,)}[kind]
        if body["agreement_backend"] not in BACKENDS or body["agreement_backend"] not in allowed:
            return "UNSUPPORTED_BACKEND"
        try:
            payload = executor.check_input(body["payload"], "payload")
        except InputError:
            return "INVALID_INPUT"
        if digest(payload) != body["input_digest"]:
            return "INPUT_DIGEST_MISMATCH"
        wall_ms = int(time.time() * 1000)
        if body["issued_at_ms"] > wall_ms + MAX_CLOCK_SKEW_MS:
            return "ISSUED_IN_THE_FUTURE"
        if wall_ms > body["issued_at_ms"] + body["stop_in_ms"] + MAX_CLOCK_SKEW_MS:
            return "EXPIRED"              # also refuses an old request replayed after a node restart
        if kind != "central":
            order_field, size, fields = (("primaries", lambda f: 3 * f + 1, TIMING_FIELDS) if kind == "bft"
                                         else ("leaders", lambda f: 2 * f + 1, CFT_TIMING_FIELDS))
            committee, order, f, timing = body["committee"], body[order_field], body["f"], body["timing"]
            if (not isinstance(committee, list) or not all(isinstance(m, str) for m in committee)
                    or len(set(committee)) != len(committee) or self.agent_id not in committee):
                return "BAD_COMMITTEE"
            if any(self.deployment.agent_key(m) is None for m in committee):
                return "UNKNOWN_MEMBER"
            if not _int(f) or len(committee) != size(f):
                return "BAD_COMMITTEE"
            if (not isinstance(order, list) or not all(isinstance(m, str) for m in order)
                    or sorted(order) != sorted(committee)):
                return "BAD_COMMITTEE"
            if kind == "bft" and isinstance(timing, dict) and set(BROADCAST_FIELDS) <= set(timing):
                fields = fields + BROADCAST_FIELDS     # rankings to every member (DEC-153)
            if (not isinstance(timing, dict) or set(timing) != set(fields) or not all(_int(timing[k]) for k in fields)
                    or (timing.get("view_timeout_ms") == 0 if kind == "bft" else min(timing.values()) < 1)):
                return "MALFORMED"
            if "ranking_deadline_ms" in timing and not 0 <= timing["ranking_margin_ms"] < timing["ranking_deadline_ms"]:
                return "MALFORMED"
        return None

    def _on_request(self, envelope: dict):
        problem = self._request_problem(envelope)
        if problem is not None:
            self.log("request_rejected", envelope["task"], envelope["attempt"], reason=problem)
            return
        body = envelope["body"]
        attempt_id = body["attempt_id"]
        if attempt_id in self.attempts or attempt_id in self.finished:
            self.log("duplicate_request_ignored", body["task_id"], attempt_id)
            return
        job = Job(body["task_id"], attempt_id, self.agent_id, body["executor"], body["result_policy"], body["payload"],
                  body["quoted_execution_ms"])
        attempt = self.attempts[attempt_id] = _Attempt(body, job)
        loop = asyncio.get_running_loop()
        attempt.handles.append(loop.call_later(body["stop_in_ms"] / 1000, self._finish, attempt_id, "ENFORCED_STOP"))
        self.log("request_received", body["task_id"], attempt_id, backend=body["agreement_backend"])
        if "leaders" in body:                   # propose, amend, rate: the run waits for the member to ask
            attempt.kind = "cft"
            ctx = par.Context(body["task_id"], attempt_id, tuple(sorted(body["committee"])), tuple(body["leaders"]),
                              body["f"], RESULT_POLICIES[body["result_policy"]])
            timing = {name[:-3]: body["timing"][name] * 1000 for name in CFT_TIMING_FIELDS}
            attempt.member = par.Member(ctx, self.agent_id, timing)
            self._act(attempt, attempt.member.on_start(self.now()))
            for _, sender, held in self._release_pending(attempt_id):
                self._on_protocol(sender, held)
            return
        if "primaries" in body:
            attempt.kind = "bft"
            committee = tuple(sorted(body["committee"]))
            ctx = Context(body["task_id"], attempt_id, committee, tuple(body["primaries"]), body["f"],
                          RESULT_POLICIES[body["result_policy"]])
            keys = PublicKeys({m: self.deployment.agent_key(m) for m in committee})
            timing = {"output_wait": body["timing"]["output_wait_ms"] * 1000,
                      "ranking_wait": body["timing"]["ranking_wait_ms"] * 1000,
                      "view_timeout": body["timing"]["view_timeout_ms"] * 1000}
            member_class = Member
            if "ranking_deadline_ms" in body["timing"]:          # rankings to every member (DEC-153)
                member_class = bft_rank_broadcast.Member
                timing.update(ranking_deadline=body["timing"]["ranking_deadline_ms"] * 1000,
                              ranking_margin=body["timing"]["ranking_margin_ms"] * 1000)
            attempt.member = member_class(ctx, self.agent_id, keys, timing, None, self.behavior, self.signer)
            self._act(attempt, attempt.member.on_start(self.now()))
            for _, sender, held in self._release_pending(attempt_id):
                self._on_protocol(sender, held)
        attempt.tasks.append(loop.create_task(self._execute(attempt)))

    def _on_cancel(self, envelope: dict):
        attempt = self.attempts.get(envelope["attempt"])
        if attempt is None:
            self.log("cancel_ignored", envelope["task"], envelope["attempt"], reason="UNKNOWN_ATTEMPT")
            return
        if attempt.member is not None:
            attempt.member.stop()
        if attempt.state == "RUNNING":
            attempt.state, outcome = "STOPPED", "stopped"
            for task in attempt.tasks:
                task.cancel()
        else:
            outcome = "already_" + attempt.state.lower()
        self.log("cancel_received", attempt.task_id, attempt.attempt_id, outcome=outcome)
        if attempt.completion is None:
            attempt.completion = self._completion(attempt, "stopped")
        self._send(attempt, ORCHESTRATOR, "completion", attempt.completion)    # sent again if already sent

    def _on_protocol(self, sender: str, envelope: dict):
        attempt_id = envelope["attempt"]
        attempt = self.attempts.get(attempt_id)
        if attempt is None:
            if attempt_id in self.finished:
                self.log("late_message", envelope["task"], attempt_id, sender=sender, type=envelope["type"])
                return
            self._hold(sender, envelope)
            return
        if attempt.member is None:
            self.log("message_ignored", attempt.task_id, attempt_id, sender=sender, type=envelope["type"],
                     reason="NOT_A_PROTOCOL_TASK")
            return
        self._act(attempt, attempt.member.on_message(self.now(), sender, envelope["type"], envelope["body"]))

    def _hold(self, sender: str, envelope: dict):
        """Keep a member's message that arrived before this node's own request for the attempt."""
        now = time.monotonic()
        if self.pending_count >= MAX_PENDING or self.pending_from[sender] >= MAX_PENDING_PER_SENDER:
            for attempt_id in list(self.pending):
                kept = [m for m in self.pending[attempt_id] if now - m[0] < PENDING_TTL_S]
                for _, old_sender, _ in self.pending[attempt_id]:
                    self.pending_from[old_sender] -= 1
                for _, kept_sender, _ in kept:
                    self.pending_from[kept_sender] += 1
                self.pending_count -= len(self.pending[attempt_id]) - len(kept)
                if kept:
                    self.pending[attempt_id] = kept
                else:
                    del self.pending[attempt_id]
        if self.pending_count >= MAX_PENDING or self.pending_from[sender] >= MAX_PENDING_PER_SENDER:
            self.log("message_dropped", envelope["task"], envelope["attempt"], sender=sender, type=envelope["type"],
                     reason="TOO_MANY_EARLY_MESSAGES")
            return
        self.pending[envelope["attempt"]].append((now, sender, envelope))
        self.pending_count += 1
        self.pending_from[sender] += 1

    def _release_pending(self, attempt_id: str) -> list:
        held = self.pending.pop(attempt_id, [])
        self.pending_count -= len(held)
        for _, sender, _ in held:
            self.pending_from[sender] -= 1
        return held

    # -- the work ----------------------------------------------------------------------------------

    def _active(self, attempt: _Attempt) -> bool:
        return self.attempts.get(attempt.attempt_id) is attempt

    async def _execute(self, attempt: _Attempt):
        try:
            text = await self.adapter.execute(attempt.job)
        except asyncio.CancelledError:
            raise
        except Exception as exc:              # the model failed: this member has no output
            if self._active(attempt) and attempt.state == "RUNNING":
                attempt.state = "FINISHED"
                self.log("execution_failed", attempt.task_id, attempt.attempt_id, error=repr(exc))
                if attempt.member is None:
                    attempt.completion = self._completion(attempt, "failed")
                    self._send(attempt, ORCHESTRATOR, "completion", attempt.completion)
            return
        if not self._active(attempt) or attempt.state != "RUNNING":
            return
        if attempt.kind == "cft":               # the member goes on: checks, rankings, the store
            self.log("work_finished", attempt.task_id, attempt.attempt_id)
            self._act(attempt, attempt.member.on_output(self.now(), text))
            return
        attempt.state = "FINISHED"
        self.log("work_finished", attempt.task_id, attempt.attempt_id)
        if attempt.member is not None:
            self._act(attempt, attempt.member.on_output(self.now(), text))
            return
        policy = RESULT_POLICIES[attempt.job.result_policy]
        result = {name: attempt.request[name] for name in CONTEXT}
        result.update(sender=self.agent_id, output_digest=policy.claim_digest(text.encode()), output=text)
        self._send(attempt, ORCHESTRATOR, "result", result)
        attempt.completion = self._completion(attempt, "finished")
        self._send(attempt, ORCHESTRATOR, "completion", attempt.completion)

    async def _rank(self, attempt: _Attempt):
        member = attempt.member
        try:
            order = await self.adapter.rank(attempt.job, member.own, dict(member.ranking_inputs))
        except asyncio.CancelledError:
            raise
        except Exception as exc:              # an honest member that cannot rank abstains
            self.log("ranking_failed", attempt.task_id, attempt.attempt_id, error=repr(exc))
            return
        if self._active(attempt):
            self._act(attempt, member.on_ranked(self.now(), list(order)))

    async def _rank_versions(self, attempt: _Attempt, values: dict, own):
        """propose, amend, rate: rank the versions of an amendment round."""
        try:
            order = await self.adapter.rank(attempt.job, own, dict(values))
        except asyncio.CancelledError:
            raise
        except Exception as exc:              # a member that cannot rank sends nothing; the leader's limit ends
            self.log("ranking_failed", attempt.task_id, attempt.attempt_id, error=repr(exc))
            return
        if self._active(attempt):
            self._act(attempt, attempt.member.on_ranked(self.now(), list(order)))

    async def _check(self, attempt: _Attempt, value):
        """propose, amend, rate: a follower's check of the leader's output."""
        try:
            approve, version = await self.adapter.check(attempt.job, value)
        except asyncio.CancelledError:
            raise
        except Exception as exc:              # a member that cannot check casts no verdict
            self.log("check_failed", attempt.task_id, attempt.attempt_id, error=repr(exc))
            return
        if self._active(attempt):
            self._act(attempt, attempt.member.on_checked(self.now(), bool(approve), version))

    def _completion(self, attempt: _Attempt, outcome: str) -> dict:
        return {"task_id": attempt.task_id, "attempt_id": attempt.attempt_id, "member": self.agent_id, "outcome": outcome}

    def _send(self, attempt: _Attempt, to: str, kind: str, body: dict):
        self.transport.send(to, kind, attempt.task_id, attempt.attempt_id, body)

    def _act(self, attempt: _Attempt, actions: list):
        """Carry out a protocol member's actions (see `bft.Member`)."""
        loop = asyncio.get_running_loop()
        for action in actions:
            kind = action[0]
            if kind == "send":
                self._send(attempt, agent_party(action[1]), action[2], action[3])
            elif kind == "reply":
                self._send(attempt, ORCHESTRATOR, "reply", action[1])
            elif kind == "timer":
                delay = max(0, action[2] - self.now()) / 1_000_000
                attempt.handles.append(loop.call_later(delay, self._on_timer, attempt, action[1]))
            elif kind == "rank" and len(action) == 1:
                attempt.tasks.append(loop.create_task(self._rank(attempt)))
            elif kind == "rank":                    # propose, amend, rate: the versions to rank, and its own
                attempt.tasks.append(loop.create_task(self._rank_versions(attempt, action[1], action[2])))
            elif kind == "run":
                attempt.tasks.append(loop.create_task(self._execute(attempt)))
            elif kind == "check":
                attempt.tasks.append(loop.create_task(self._check(attempt, action[2])))
            elif kind == "decided":
                if attempt.kind == "cft" and attempt.state == "RUNNING":
                    attempt.state = "FINISHED"
                if attempt.completion is None:
                    attempt.completion = self._completion(attempt, "decided")
                    self._send(attempt, ORCHESTRATOR, "completion", attempt.completion)
            else:
                self.log(action[1], attempt.task_id, attempt.attempt_id, **action[2])

    def _on_timer(self, attempt: _Attempt, name: str):
        if self._active(attempt):
            self._act(attempt, attempt.member.on_timer(self.now(), name))

    def _finish(self, attempt_id: str, reason: str):
        """The attempt's stop boundary (or the node's shutdown): stop everything and forget it."""
        attempt = self.attempts.pop(attempt_id, None)
        if attempt is None:
            return
        if attempt.member is not None:
            attempt.member.stop()
        for handle in attempt.handles:
            handle.cancel()
        for task in attempt.tasks:
            task.cancel()
        self._release_pending(attempt_id)
        self.finished[attempt_id] = None
        while len(self.finished) > MAX_FINISHED:
            self.finished.popitem(last=False)
        self.log("attempt_closed", attempt.task_id, attempt_id, reason=reason, state=attempt.state,
                 decided=attempt.member is not None and attempt.member.decided is not None)
