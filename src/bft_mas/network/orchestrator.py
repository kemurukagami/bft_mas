"""Plan one batch and run it over the network (DECISIONS DEC-93).

`Orchestrator.run` plans with an injected solver, then:

1. connects to the node of every selected agent, and rechecks the plan at the decision time
   (`runtime.recheck`); an unreachable or undeployed member rejects the dispatch;
2. holds the slots and charges every task, as the simulator does;
3. sends each member its request: the task, its input, and, for a BFT committee under
   `rank-pbft-net-v1`, the committee, `f`, the order of primaries, and the time limits;
4. collects. Direct and CFT tasks, and BFT tasks under `central-net-v1`, report results to the
   orchestrator's central collector (`simulation/collector.Collector`, as `central-sim-v1`, but it
   commits at once). Under `rank-pbft-net-v1` a BFT committee agrees among its members and the
   orchestrator plays the client (`ReplyCollector`): `f + 1` equal replies decide;
5. cancels the members that have not finished once a task is decided, expires undecided tasks at
   their deadline, and releases holds on completion notices or at the stop boundary.

Time zero is when the run starts, and the scenario's `planning_time` stands for that moment:
deadlines keep their offsets from it. Every run draws a fresh run ID, so attempts, and the
signed records that name them, never repeat between runs.
"""

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import secrets
import time

from bft_mas import __version__
from bft_mas.application import PlanningResult, Solver, plan as plan_batch
from bft_mas.domain import Candidate, Mode, stable_id, to_data
from bft_mas.network.crypto import PrivateKey, PublicKeys
from bft_mas.network.records import (
    CENTRAL_BACKEND, ORCHESTRATOR, PROTOCOLS_BACKEND, RANK_PBFT_BACKEND, Batch, Deployment, agent_party,
)
from bft_mas.network.transport import Transport
from bft_mas.policies import microseconds
from bft_mas.runtime import (
    CHARGING_POLICY, EPOCH, TERMINAL, SlotLedger, TaskState, attempt_id, charge, plan_id, recheck, threshold, transition,
)
from bft_mas.simulation.collector import Collector
from bft_mas.protocols import cft as par
from bft_mas.protocols.bft import Context, ReplyCollector, primaries
from bft_mas.workloads import EXECUTORS, RESULT_POLICIES, digest

RUNTIME_VERSION = "net-runtime-v1"
TRANSPORT_VERSION = "tcp-ed25519-v1"
EXIT_CODES = {"COMPLETED": 0, "INVALID_INPUT": 2, "ERROR": 5, "DISPATCH_REJECTED": 6, "COMPLETED_WITH_FAILURES": 7}
NOT_DISPATCHED_EXIT = {"INFEASIBLE": 3, "GENERATION_LIMIT": 4, "UNRESOLVED": 4, "ERROR": 5}
CLOSE_SLACK_S = 5.0          # after the last stop boundary, a run that has not closed is an error


@dataclass(frozen=True)
class OnlineResult:
    run_status: str
    reason: str | None
    manifest: dict
    input: dict
    planning: PlanningResult | None
    dispatch: dict
    memberships: list
    tasks: list
    accounting: dict
    metrics: dict
    journal: list
    diagnostics: dict


def exit_code(result: OnlineResult) -> int:
    if result.run_status == "NOT_DISPATCHED":
        return NOT_DISPATCHED_EXIT[result.planning.planning_status]
    return EXIT_CODES[result.run_status]


@dataclass
class _Task:
    candidate: Candidate
    attempt_id: str
    deadline: int                     # µs after time zero
    boundary: int                     # deadline plus the stop grace
    backend: str
    collector: Collector | ReplyCollector | par.AnswerCollector
    ctx: Context | par.Context | None
    state: TaskState
    reason: str | None = None
    decided_at: int | None = None
    committed: str | None = None
    completions: set = field(default_factory=set)
    cleanup_at: int | None = None
    kind: str = "central"            # central, bft (rank, then agree), or cft (propose, amend, rate)

    @property
    def protocol(self) -> bool:
        return self.ctx is not None


class Orchestrator:
    def __init__(self, batch: Batch, deployment: Deployment, key: PrivateKey, solver: Solver, sink=None):
        self.batch, self.deployment, self.key, self.solver, self.sink = batch, deployment, key, solver, sink
        self._t0 = time.monotonic()
        self.started_at = datetime.now(timezone.utc)
        self.journal: list[dict] = []
        self.tasks: dict[str, _Task] = {}
        self.ledger: SlotLedger | None = None
        self.transport: Transport | None = None
        self.late_messages = 0
        self.dispatched_at: int | None = None
        self.closed_at: int | None = None
        self._done: asyncio.Event | None = None
        self._handles: list = []

    def now(self) -> int:
        return int((time.monotonic() - self._t0) * 1_000_000)

    def log(self, event: str, task_id: str | None = None, agent_id: str | None = None, **detail):
        entry = {"at_us": self.now(), "event": event, "task_id": task_id, "agent_id": agent_id}
        if detail:
            entry["detail"] = detail
        self.journal.append(entry)
        if self.sink is not None:
            self.sink(entry)

    def _transport_log(self, event: str, **detail):
        self.log(event, **detail)

    # -- the run ---------------------------------------------------------------------------------

    async def run(self, host: str | None = None, port: int | None = None) -> OnlineResult:
        """Plan and run the batch. `host` and `port` replace the deployment's listening address."""
        snapshot = self.batch.planning
        start = time.perf_counter()
        planning = plan_batch(snapshot, self.solver)
        wall = {"planning_ms": (time.perf_counter() - start) * 1000}
        solver = planning.solver.solver_version if planning.solver else None
        manifest = {"batch_id": self.batch.batch_id, "snapshot_id": snapshot.snapshot_id, "plan_id": None,
                    "run_id": None, "started_at": to_data(self.started_at),
                    "versions": {"software": __version__, "solver": solver, **self._versions()}}
        dispatch = {"decision_at_us": None, "decision_time": None, "dispatched": False, "recheck_reasons": [],
                    "selected_candidates": []}
        common = dict(manifest=manifest, input=self.batch.normalized(), planning=planning, dispatch=dispatch)
        if not planning.accepted:
            return self._undispatched("NOT_DISPATCHED", planning.planning_status, common, wall)
        plan = planning.solver.plan
        manifest["plan_id"] = plan_id(snapshot.snapshot_id, plan.selected)
        dispatch["selected_candidates"] = sorted(c.candidate_id for c in plan.selected)
        self._done = asyncio.Event()
        self.transport = Transport(ORCHESTRATOR, self.key, self.deployment.parties, self._deliver, self._transport_log)
        try:
            endpoint = self.deployment.orchestrator
            await self.transport.listen(endpoint.host if host is None else host, endpoint.port if port is None else port)
            members = sorted({m for c in plan.selected for m in c.members})
            missing = [m for m in members if self.deployment.agent_key(m) is None]
            present = [m for m in members if m not in missing]
            reached = await asyncio.gather(*(self.transport.connect(agent_party(m)) for m in present))
            decision_us = self.now()
            decision_time = snapshot.planning_time + timedelta(microseconds=decision_us)
            dispatch.update(decision_at_us=decision_us, decision_time=to_data(decision_time))
            reasons = list(recheck(snapshot, plan.selected, decision_time))
            reasons += [f"{m}:NOT_DEPLOYED" for m in missing]
            reasons += [f"{m}:UNREACHABLE" for m, ok in zip(present, reached) if not ok]
            if reasons:
                dispatch["recheck_reasons"] = reasons
                return self._undispatched("DISPATCH_REJECTED", "DISPATCH_RECHECK_FAILED", common, wall)
            self.ledger = SlotLedger(snapshot)
            if not self.ledger.reserve(plan.selected, decision_us):
                raise RuntimeError("slot holds failed after a successful recheck")
            charges = charge(plan.selected, {t.task_id: t.budget for t in snapshot.tasks})
            # A fresh nonce: two runs of the same batch never share attempt IDs (DEC-93).
            manifest["run_id"] = run = stable_id({"batch_id": self.batch.batch_id, "plan_id": manifest["plan_id"],
                                                  "versions": self._versions(), "nonce": secrets.token_hex(16)})
            dispatch["dispatched"] = True
            self._dispatch(plan.selected, run)
            last = max(t.boundary for t in self.tasks.values())
            try:
                await asyncio.wait_for(self._done.wait(), max(0, last - self.now()) / 1_000_000 + CLOSE_SLACK_S)
            except asyncio.TimeoutError:
                raise RuntimeError("the run did not close after the last stop boundary") from None
            try:
                await self.transport.flush(1.0)           # let the last cancellations leave
            except asyncio.TimeoutError:
                self.log("flush_timed_out")
        except RuntimeError as exc:
            return OnlineResult("ERROR", str(exc), **common, memberships=[], tasks=[], accounting={}, metrics={},
                                journal=self.journal, diagnostics={"wall_clock": wall})
        finally:
            for handle in self._handles:
                handle.cancel()
            await self.transport.close()
        return self._report(plan, charges, common, wall)

    def _versions(self) -> dict:
        tasks = self.batch.planning.tasks
        return {"runtime": RUNTIME_VERSION, "transport": TRANSPORT_VERSION,
                "agreement_backend": self.batch.agreement_backend, "charging": CHARGING_POLICY,
                "workloads": sorted({t.executor for t in tasks}), "result_policies": sorted({t.result_policy for t in tasks})}

    def _undispatched(self, status: str, reason: str, common: dict, wall: dict) -> OnlineResult:
        tasks = [{"task_id": t.task_id, "state": str(TaskState.READY), "reason": None, "attempt_id": None}
                 for t in self.batch.planning.tasks]
        return OnlineResult(status, reason, **common, memberships=[], tasks=tasks,
                            accounting={"policy": CHARGING_POLICY, "tasks": [], "planned_cost": 0, "charged_cost": 0},
                            metrics={"dispatched_tasks": 0, "completion_rate": None}, journal=self.journal,
                            diagnostics={"wall_clock": wall})

    def _dispatch(self, selected: tuple[Candidate, ...], run: str):
        snapshot = self.batch.planning
        tasks = {t.task_id: t for t in snapshot.tasks}
        quotes = {(q.task_id, q.agent_id): q.execution_ms for q in snapshot.quotes}
        payloads = dict(self.batch.inputs)
        loop = asyncio.get_running_loop()
        self.dispatched_at = self.now()
        self.log("dispatched", tasks=sorted(c.task_id for c in selected))
        for c in sorted(selected, key=lambda c: c.task_id):
            task = tasks[c.task_id]
            attempt = attempt_id(run, c.task_id)
            deadline = microseconds(task.deadline_at - snapshot.planning_time)
            boundary = deadline + self.batch.stop_grace_ms * 1000
            state = TaskState.SUBMITTED
            for step in (TaskState.READY, TaskState.RESERVED, TaskState.RUNNING):
                state = transition(state, step)
            policy = RESULT_POLICIES[task.result_policy]
            backend = self.batch.agreement_backend
            bft = backend in (RANK_PBFT_BACKEND, PROTOCOLS_BACKEND) and c.mode == Mode.BFT
            cft = backend == PROTOCOLS_BACKEND and c.mode == Mode.CFT
            if cft:
                ctx = par.Context(c.task_id, attempt, tuple(sorted(c.members)), par.leaders(c.members, c.leader), c.f,
                                  policy)
                entry = _Task(c, attempt, deadline, boundary, backend, par.AnswerCollector(ctx), ctx, state, kind="cft")
            elif bft:
                ctx = Context(c.task_id, attempt, tuple(sorted(c.members)), primaries(c.members, c.leader), c.f, policy)
                collector = ReplyCollector(ctx, PublicKeys({m: self.deployment.agent_key(m) for m in c.members}))
                entry = _Task(c, attempt, deadline, boundary, backend, collector, ctx, state, kind="bft")
            else:
                context = {"task_id": c.task_id, "task_version": task.version, "attempt_id": attempt, "epoch": EPOCH,
                           "input_digest": task.input_digest, "result_policy": task.result_policy,
                           "agreement_backend": CENTRAL_BACKEND}
                collector = Collector(c.task_id, context, c.members, c.mode, c.f, policy)
                entry = _Task(c, attempt, deadline, boundary, CENTRAL_BACKEND, collector, None, state)
            self.tasks[c.task_id] = entry
            now = self.now()
            self._handles.append(loop.call_later(max(0, deadline - now) / 1e6, self._on_deadline, c.task_id))
            self._handles.append(loop.call_later(max(0, boundary - now) / 1e6, self._on_boundary, c.task_id))
            for member in c.members:
                body = {"task_id": c.task_id, "task_version": task.version, "attempt_id": attempt, "epoch": EPOCH,
                        "member": member, "input_ref": task.input_ref, "input_digest": task.input_digest,
                        "executor": task.executor, "result_policy": task.result_policy,
                        "agreement_backend": entry.backend, "payload": payloads[task.input_ref],
                        "quoted_execution_ms": quotes[c.task_id, member],
                        "issued_at_ms": int(time.time() * 1000), "stop_in_ms": max(0, boundary - now) // 1000}
                if cft:
                    t = self.batch.propose_amend_rate
                    body.update(committee=list(entry.ctx.members), leaders=list(entry.ctx.leaders), f=c.f,
                                timing={"leader_wait_ms": t.leader_wait_ms, "ballot_wait_ms": t.ballot_wait_ms,
                                        "ranking_wait_ms": t.ranking_wait_ms, "store_wait_ms": t.store_wait_ms})
                elif bft:
                    timing = self.batch.rank_pbft
                    body.update(committee=list(entry.ctx.members), primaries=list(entry.ctx.primaries), f=c.f,
                                timing={"output_wait_ms": timing.output_wait_ms, "ranking_wait_ms": timing.ranking_wait_ms,
                                        "view_timeout_ms": timing.view_timeout_ms})
                    if timing.broadcast:                  # rankings to every member (DEC-153)
                        body["timing"].update(ranking_deadline_ms=timing.broadcast.ranking_deadline_ms,
                                              ranking_margin_ms=timing.broadcast.ranking_margin_ms)
                self.transport.send(agent_party(member), "request", c.task_id, attempt, body)

    # -- inbound ---------------------------------------------------------------------------------

    def _deliver(self, sender: str, envelope: dict):
        kind, agent = envelope["type"], sender.partition(":")[2]
        run = self.tasks.get(envelope["task"])
        if not sender.startswith("agent:") or run is None or envelope["attempt"] != run.attempt_id:
            self.log("message_ignored", envelope["task"], agent or None, type=kind, reason="UNKNOWN_ATTEMPT")
            return
        if kind == "completion":
            self._on_completion(run, agent, envelope["body"])
        elif kind == "result" and not run.protocol:
            self._on_result(run, agent, envelope["body"])
        elif kind == "reply" and run.protocol:
            self._on_reply(run, agent, envelope["body"])
        else:
            self.log("message_ignored", run.candidate.task_id, agent, type=kind, reason="UNEXPECTED_TYPE")

    def _on_completion(self, run: _Task, agent: str, body: dict):
        task_id = run.candidate.task_id
        if agent not in run.candidate.members:
            self.log("message_ignored", task_id, agent, type="completion", reason="NOT_A_MEMBER")
            return
        run.completions.add(agent)
        outcome = body.get("outcome")
        self.log("completion_received", task_id, agent, outcome=outcome if isinstance(outcome, str) else None)
        self._release(run, agent, "COMPLETION_NOTICE")
        self._check_done()

    def _on_result(self, run: _Task, agent: str, body: dict):
        task_id = run.candidate.task_id
        if run.state in TERMINAL:              # a terminal result is never overwritten
            self.late_messages += 1
            self.log("late_result", task_id, agent, state=str(run.state))
            return
        counted = run.collector.receive(self.now(), agent, body)
        self.log("result_received", task_id, agent, counted_as=counted)
        status = run.collector.status()
        if status == "QUORUM":
            run.committed = run.collector.select_quorum(self.now())
            self._decide(run, TaskState.SUCCEEDED, None)
        elif status == "IMPOSSIBLE":
            self._decide(run, TaskState.FAILED, "NO_MATCHING_QUORUM")

    def _on_reply(self, run: _Task, agent: str, body: dict):
        task_id = run.candidate.task_id
        if run.state in TERMINAL:
            self.late_messages += 1
            self.log("late_reply", task_id, agent, state=str(run.state))
            return
        counted = run.collector.receive(self.now(), agent, body)
        self.log("reply_received", task_id, agent, counted_as=counted)
        accepted, result = run.collector.accepted()
        if not accepted:
            return
        run.collector.quorum = (result, self.now())
        if result is None:
            self._decide(run, TaskState.FAILED, "NO_ANSWER")
        else:
            run.committed = result
            self._decide(run, TaskState.SUCCEEDED, None)

    # -- decisions, deadlines, holds -------------------------------------------------------------

    def _decide(self, run: _Task, state: TaskState, reason: str | None):
        run.state = transition(run.state, state)
        run.decided_at, run.reason = self.now(), reason
        self.log("decision", run.candidate.task_id, state=str(state), reason=reason)
        for member in run.candidate.members:
            if member not in run.completions:
                self.transport.send(agent_party(member), "cancel", run.candidate.task_id, run.attempt_id,
                                    {"task_id": run.candidate.task_id, "attempt_id": run.attempt_id, "member": member})
        self._check_done()

    def _on_deadline(self, task_id: str):
        run = self.tasks[task_id]
        if run.state not in TERMINAL:
            self._decide(run, TaskState.EXPIRED, "NO_DECISION_BY_DEADLINE" if run.protocol else "NO_QUORUM_BY_DEADLINE")

    def _on_boundary(self, task_id: str):
        run = self.tasks[task_id]
        for member in run.candidate.members:
            self._release(run, member, "ENFORCED_STOP")
        self._check_done()

    def _release(self, run: _Task, member: str, reason: str):
        task_id = run.candidate.task_id
        if self.ledger.release(task_id, member, self.now(), reason):
            self.log("hold_released", task_id, member, reason=reason)
            if not self.ledger.task_held(task_id):
                run.cleanup_at = self.now()

    def _check_done(self):
        if (self.closed_at is None and all(t.state in TERMINAL for t in self.tasks.values())
                and not self.ledger.holds):
            self.closed_at = self.now()
            self.log("run_closed")
            self._done.set()

    # -- the report ------------------------------------------------------------------------------

    def _report(self, plan, charges: dict, common: dict, wall: dict) -> OnlineResult:
        tasks_by_id = {t.task_id: t for t in self.batch.planning.tasks}
        payloads = dict(self.batch.inputs)
        memberships, tasks = [], []
        for task_id, run in sorted(self.tasks.items()):
            c = run.candidate
            membership = {"task_id": task_id, "attempt_id": run.attempt_id, "epoch": EPOCH, "mode": str(c.mode),
                          "f": c.f, "members": list(c.members), "leader": c.leader, "threshold": threshold(c.mode, c.f),
                          "agreement_backend": run.backend}
            if run.kind == "bft":
                membership.update(reply_threshold=run.ctx.f + 1, primaries=list(run.ctx.primaries))
            elif run.kind == "cft":
                membership.update(reply_threshold=1, leaders=list(run.ctx.leaders))
            memberships.append(membership)
            task = tasks_by_id[task_id]
            workload, payload = EXECUTORS[task.executor], payloads[task.input_ref]
            expected = workload.execute(payload)
            succeeded = run.state == TaskState.SUCCEEDED
            committed = run.collector.outputs[run.committed] if succeeded else None
            released = {m: self.ledger.released.get((task_id, m)) for m in c.members}
            tasks.append({
                "task_id": task_id, "state": str(run.state), "reason": run.reason, "attempt_id": run.attempt_id,
                "agreement_backend": run.backend, "decided_at_us": run.decided_at, "cleanup_at_us": run.cleanup_at,
                "committed": ({"digest": run.committed, "member": committed[0], "output": committed[1]}
                              if succeeded else None),
                "estimated_latency_ms": c.latency_ms,
                "observed_latency_us": run.decided_at - self.dispatched_at if succeeded else None,
                "deadline_missed": run.state == TaskState.EXPIRED,
                "members": [{"agent_id": m, "completion": m in run.completions,
                             "hold_released_at_us": released[m] and released[m][0],
                             "release_reason": released[m] and released[m][1]} for m in c.members],
                "evidence": run.collector.evidence(),
                # Only the batch's author knows the right answer; it never influences the run.
                "harness": {"expected": {"digest": digest(expected), "output": expected},
                            "correct": workload.correct(committed[1], payload) if succeeded else None},
            })
        succeeded = sum(t["state"] == "SUCCEEDED" for t in tasks)
        transport = self.transport
        metrics = {
            "dispatched_tasks": len(tasks), "succeeded_tasks": succeeded,
            "completion_rate": succeeded / len(tasks) if tasks else None,
            "deadline_misses": sum(t["deadline_missed"] for t in tasks),
            "dispatch_at_us": self.dispatched_at, "closed_at_us": self.closed_at,
            "messages": {kind: dict(sorted(counts.items())) for kind, counts in transport.counts.items()},
            "bytes": {kind: dict(sorted(counts.items())) for kind, counts in transport.bytes.items()},
            "rejected_envelopes": dict(sorted(transport.rejected.items())),
        }
        accounting = {"policy": CHARGING_POLICY, "tasks": [{"task_id": t, **charges[t]} for t in sorted(charges)],
                      "planned_cost": sum(v["planned_cost"] for v in charges.values()),
                      "charged_cost": sum(v["charged_cost"] for v in charges.values())}
        diagnostics = {"wall_clock": wall, "late_messages": self.late_messages, "transport_errors": list(transport.errors)}
        status = "COMPLETED" if succeeded == len(tasks) else "COMPLETED_WITH_FAILURES"
        return OnlineResult(status, None, **common, memberships=memberships, tasks=tasks, accounting=accounting,
                            metrics=metrics, journal=self.journal, diagnostics=diagnostics)


async def orchestrate(batch: Batch, deployment: Deployment, key: PrivateKey, solver: Solver, host=None, port=None,
                      sink=None) -> OnlineResult:
    return await Orchestrator(batch, deployment, key, solver, sink).run(host, port)
