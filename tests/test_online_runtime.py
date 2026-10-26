"""The networked runtime end to end (DECISIONS DEC-93): agent nodes and the orchestrator on local ports
in one process, exchanging Ed25519-signed messages over TCP. The protocol code is the simulator's
(`rank_pbft.Member`); these tests check that it runs the same over a real network, that faults are
handled, and what a node refuses."""

import asyncio
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from bft_mas.interfaces.cli import main
from bft_mas.interfaces.deployment import write_key
from bft_mas.network.records import ORCHESTRATOR
from bft_mas.workloads import canonical_bytes, digest

from online import AGENTS, FAST, Cluster, batch, deployment_document, new_keys, run_cluster
from test_rank_pbft import byz

ROOT = Path(__file__).resolve().parents[1]
SOURCE = {**os.environ, "PYTHONPATH": str(ROOT / "src")}     # the commands run this tree's package
PROTOCOL = {"output": 12, "ranking": 3, "pre_prepare": 3, "prepare": 9, "commit": 12, "reply": 4}


def protocol_sent(cluster) -> dict:
    return {kind: count for kind, count in cluster.sent().items() if kind in PROTOCOL}


def decisions(cluster, agents=AGENTS) -> dict:
    return {a: [e["detail"] for e in cluster.events("decided", a)] for a in agents}


class Hanging:
    """A model that never answers; `started` is set once it has been asked."""
    name = "hanging"

    def __init__(self):
        self.started = asyncio.Event()

    async def execute(self, job):
        self.started.set()
        await asyncio.Event().wait()

    async def rank(self, job, own, values):
        await asyncio.Event().wait()


# -- normal cases ------------------------------------------------------------------------------------

def test_bft_committee_agrees_over_tcp():
    cluster, result = run_cluster(batch("bft_f1", deadline_s=5))
    assert result.run_status == "COMPLETED" and result.reason is None
    t = result.tasks[0]
    assert t["state"] == "SUCCEEDED" and t["agreement_backend"] == "rank-pbft-net-v1"
    assert t["committed"]["output"] == {"sum": 21} and t["harness"]["correct"]
    assert protocol_sent(cluster) == PROTOCOL                       # the simulator's normal-case counts
    found = decisions(cluster)
    assert all(len(d) == 1 and d[0]["view"] == 0 for d in found.values())
    assert len({d[0]["bundle_digest"] for d in found.values()}) == 1
    assert not cluster.errors() and not cluster.rejected()
    assert result.metrics["messages"]["sent"]["request"] == 4
    assert all(m["release_reason"] == "COMPLETION_NOTICE" for m in t["members"])
    assert (result.accounting["planned_cost"], result.accounting["charged_cost"]) == (127, 109)
    m = result.memberships[0]
    assert (m["reply_threshold"], m["primaries"], m["threshold"]) == (2, ["a1", "a2", "a3", "a4"], 3)
    assert t["evidence"]["threshold"] == 2 and result.diagnostics["transport_errors"] == []


def test_cft_committee_reports_to_the_central_collector():
    cluster, result = run_cluster(batch("cft_f1", deadline_s=5), agents=("a1", "a2", "a3", "a4", "a5"))
    t = result.tasks[0]
    assert result.run_status == "COMPLETED" and t["agreement_backend"] == "central-net-v1"
    assert t["committed"]["output"] == {"sum": 40} and t["harness"]["correct"]
    assert len(t["evidence"]["votes"]) >= 2 and t["evidence"]["threshold"] == 2
    assert not protocol_sent(cluster) and cluster.sent()["result"] == 3


def test_a_bft_committee_under_the_central_backend_does_not_run_the_protocol():
    cluster, result = run_cluster(batch("bft_f1", deadline_s=5, backend="central-net-v1"))
    t = result.tasks[0]
    assert result.run_status == "COMPLETED" and t["agreement_backend"] == "central-net-v1"
    assert not protocol_sent(cluster) and t["evidence"]["threshold"] == 3


def test_answers_written_differently_are_decided_by_ranking():
    cluster, result = run_cluster(batch("math_bft"))
    t = result.tasks[0]
    assert result.run_status == "COMPLETED" and t["harness"]["correct"]
    rankings = cluster.events("ranked")
    assert len(rankings) == 4 and all(len(e["detail"]["order"]) == 4 for e in rankings)    # four wordings


# -- faults ------------------------------------------------------------------------------------------

def test_a_silent_primary_is_replaced():
    cluster, result = run_cluster(batch("bft_f1", deadline_s=5, timing={"view_timeout_ms": 200}),
                                  behaviors={"a1": byz("a1", silent_primary=True)})
    assert result.run_status == "COMPLETED" and result.tasks[0]["harness"]["correct"]
    found = decisions(cluster, ("a2", "a3", "a4"))
    assert {d[0]["view"] for d in found.values()} == {1}


def test_an_equivocating_primary_is_exposed_and_replaced():
    cluster, result = run_cluster(batch("bft_f1", deadline_s=5, timing={"view_timeout_ms": 500}),
                                  behaviors={"a1": byz("a1", equivocate_to=("a2",), equivocate_omit=("a4",))})
    assert result.run_status == "COMPLETED" and result.tasks[0]["harness"]["correct"]
    assert any(e["detail"]["kind"] == "two_headers" for e in cluster.events("proof"))
    honest = decisions(cluster, ("a2", "a3", "a4"))
    assert len({d[0]["bundle_digest"] for d in honest.values() if d}) == 1


def test_a_member_whose_model_hangs_is_outvoted():
    cluster, result = run_cluster(batch("bft_f1", deadline_s=5, timing={"output_wait_ms": 300}),
                                  adapters={"a4": Hanging()})
    t = result.tasks[0]
    assert result.run_status == "COMPLETED" and t["harness"]["correct"]
    a4 = next(m for m in t["members"] if m["agent_id"] == "a4")
    assert a4["release_reason"] == "COMPLETION_NOTICE"          # it answered the cancellation
    assert cluster.events("cancel_received", "a4")[0]["detail"]["outcome"] == "stopped"


def test_a_node_that_crashes_after_dispatch():
    async def scenario():
        hang = Hanging()
        cluster = Cluster(adapters={"a4": hang})
        await cluster.start()
        try:
            run = asyncio.create_task(cluster.orchestrate(batch("bft_f1", deadline_s=1.5, grace_ms=100,
                                                                timing={"output_wait_ms": 300})))
            await asyncio.wait_for(hang.started.wait(), 5)
            await cluster.nodes["a4"].stop()
            return await run
        finally:
            await cluster.stop()
    result = asyncio.run(scenario())
    t = result.tasks[0]
    assert result.run_status == "COMPLETED" and t["harness"]["correct"]
    a4 = next(m for m in t["members"] if m["agent_id"] == "a4")
    assert a4["release_reason"] == "ENFORCED_STOP" and not a4["completion"]
    assert result.metrics["messages"]["dropped"].get("cancel") == 1


def test_too_few_answers_expire_at_the_deadline():
    cluster, result = run_cluster(batch("bft_f1", deadline_s=1, grace_ms=100), adapters={"a3": Hanging(), "a4": Hanging()})
    t = result.tasks[0]
    assert result.run_status == "COMPLETED_WITH_FAILURES"
    assert (t["state"], t["reason"], t["deadline_missed"]) == ("EXPIRED", "NO_DECISION_BY_DEADLINE", True)
    assert not cluster.events("ranked")


def test_an_unreachable_member_rejects_the_dispatch():
    async def scenario():
        cluster = Cluster()
        await cluster.start(skip=("a4",))
        try:
            return cluster, await cluster.orchestrate(batch("bft_f1", deadline_s=5))
        finally:
            await cluster.stop()
    cluster, result = asyncio.run(scenario())
    assert (result.run_status, result.reason) == ("DISPATCH_REJECTED", "DISPATCH_RECHECK_FAILED")
    assert result.dispatch["recheck_reasons"] == ["a4:UNREACHABLE"] and not result.dispatch["dispatched"]
    assert result.accounting["charged_cost"] == 0 and not cluster.events("request_received")


def test_an_undeployed_member_rejects_the_dispatch():
    cluster, result = run_cluster(batch("bft_f1", deadline_s=5), deployed=("a1", "a2", "a3"))
    assert result.run_status == "DISPATCH_REJECTED" and result.dispatch["recheck_reasons"] == ["a4:NOT_DEPLOYED"]


def test_an_infeasible_batch_is_not_dispatched():
    from online import batch_document
    from bft_mas.interfaces.deployment import parse_batch

    data = batch_document("bft_f1", deadline_s=0.1)
    cluster, result = run_cluster(parse_batch(data))
    assert (result.run_status, result.reason) == ("NOT_DISPATCHED", "INFEASIBLE")


def test_two_runs_of_one_batch_never_share_attempts():
    first = run_cluster(batch("bft_f1", deadline_s=5))[1]
    second = run_cluster(batch("bft_f1", deadline_s=5))[1]
    assert first.manifest["batch_id"] == second.manifest["batch_id"]
    assert first.manifest["plan_id"] == second.manifest["plan_id"]
    assert first.manifest["run_id"] != second.manifest["run_id"]
    assert first.tasks[0]["attempt_id"] != second.tasks[0]["attempt_id"]


# -- what a node refuses -----------------------------------------------------------------------------

def request_body(run_batch, member="a1", attempt="att-1", backend="rank-pbft-net-v1", **changes) -> dict:
    task = run_batch.planning.tasks[0]
    body = {"task_id": task.task_id, "task_version": task.version, "attempt_id": attempt, "epoch": 1, "member": member,
            "input_ref": task.input_ref, "input_digest": task.input_digest, "executor": task.executor,
            "result_policy": task.result_policy, "agreement_backend": backend,
            "payload": dict(run_batch.inputs)[task.input_ref], "quoted_execution_ms": 10,
            "issued_at_ms": int(time.time() * 1000), "stop_in_ms": 5000}
    if backend == "rank-pbft-net-v1":
        body.update(committee=list(AGENTS), primaries=list(AGENTS), f=1, timing=dict(FAST))
    body.update(changes)
    return body


def message(body, kind="request", attempt=None) -> dict:
    return {"type": kind, "task": body.get("task_id", "task-1"), "attempt": attempt or body.get("attempt_id", "att-1"),
            "body": body}


def on_node(test, **cluster_options):
    """Run `test(node, cluster)` against node a1, which is not listening; its sends are dropped."""
    async def scenario():
        cluster = Cluster(**cluster_options)
        try:
            return test(cluster.nodes["a1"], cluster)
        finally:
            await asyncio.sleep(0)
            await cluster.stop()
    return asyncio.run(scenario())


@pytest.mark.parametrize("changes,reason", [
    (dict(member="a2"), "WRONG_MEMBER"),
    (dict(issued_at_ms=int(time.time() * 1000) - 3_600_000), "EXPIRED"),
    (dict(issued_at_ms=int(time.time() * 1000) + 3_600_000), "ISSUED_IN_THE_FUTURE"),
    (dict(payload={"values": [1, 2]}), "INPUT_DIGEST_MISMATCH"),
    (dict(payload={"values": "x"}), "INVALID_INPUT"),
    (dict(committee=["a2", "a3", "a4", "a5"], primaries=["a2", "a3", "a4", "a5"]), "BAD_COMMITTEE"),
    (dict(committee=["a1", "a2", "a3"], primaries=["a1", "a2", "a3"]), "BAD_COMMITTEE"),
    (dict(committee=["a1", "a2", "a3", "zz"], primaries=["a1", "a2", "a3", "zz"]), "UNKNOWN_MEMBER"),
    (dict(primaries=["a1", "a2", "a3", "a3"]), "BAD_COMMITTEE"),
    (dict(agreement_backend="rank-pbft-sim-v1"), "UNSUPPORTED_BACKEND"),
    (dict(agreement_backend="central-net-v1"), "UNSUPPORTED_BACKEND"),
    (dict(executor="pure-python-v1"), "UNSUPPORTED_WORKLOAD"),
    (dict(timing={"output_wait_ms": 1, "ranking_wait_ms": 1, "view_timeout_ms": 0}), "MALFORMED"),
    (dict(stop_in_ms=True), "MALFORMED"),
    (dict(extra=1), "MALFORMED"),
])
def test_a_node_refuses_bad_requests(changes, reason):
    def test(node, cluster):
        node._deliver(ORCHESTRATOR, message(request_body(batch("bft_f1"), **changes)))
        rejected = [e for e in node.journal if e["event"] == "request_rejected"]
        assert [e["detail"]["reason"] for e in rejected] == [reason] and not node.attempts
    on_node(test)


def test_requests_and_cancellations_come_only_from_the_orchestrator():
    def test(node, cluster):
        body = request_body(batch("bft_f1"))
        node._deliver("agent:a2", message(body))
        node._deliver("agent:a2", message({}, kind="cancel", attempt="att-1"))
        node._deliver(ORCHESTRATOR, message(body, kind="output"))
        ignored = [e["detail"]["type"] for e in node.journal if e["event"] == "message_ignored"]
        assert ignored == ["request", "cancel", "output"] and not node.attempts
    on_node(test)


def test_a_repeated_request_is_ignored():
    def test(node, cluster):
        body = request_body(batch("bft_f1"))
        node._deliver(ORCHESTRATOR, message(body))
        node._deliver(ORCHESTRATOR, message(body))
        assert [e["event"] for e in node.journal].count("duplicate_request_ignored") == 1
    on_node(test)


def test_member_messages_that_arrive_before_the_request_are_kept():
    def test(node, cluster):
        a2 = cluster.nodes["a2"]
        output = {"sum": 21}
        entry = a2.signer.sign({"type": "output", "task": "task-1", "attempt": "att-1", "author": "a2",
                                "digest": digest(output)})
        early = {"type": "output", "task": "task-1", "attempt": "att-1",
                 "body": {"entry": entry, "output": canonical_bytes(output).decode()}}
        node._deliver("agent:a2", early)
        assert node.pending_count == 1 and not node.attempts
        node._deliver(ORCHESTRATOR, message(request_body(batch("bft_f1"))))
        assert node.pending_count == 0 and node.attempts["att-1"].member.by_author == {"a2": digest(output)}
    on_node(test)


def test_a_cancellation_stops_a_running_member_and_reports_it():
    async def scenario():
        hang = Hanging()
        cluster = Cluster(adapters={"a1": hang})
        node = cluster.nodes["a1"]
        try:
            body = request_body(batch("cft_f1"), backend="central-net-v1")
            node._deliver(ORCHESTRATOR, message(body))
            await asyncio.wait_for(hang.started.wait(), 5)
            node._deliver(ORCHESTRATOR, message({"task_id": "task-1", "attempt_id": "att-1", "member": "a1"},
                                                kind="cancel"))
            assert node.attempts["att-1"].state == "STOPPED"
            assert node.attempts["att-1"].completion["outcome"] == "stopped"
            assert node.transport.counts["sent"]["completion"] == 1
        finally:
            await cluster.stop()
    asyncio.run(scenario())


# -- the commands, as separate processes ---------------------------------------------------------------

def test_keygen(tmp_path, capsys):
    path = tmp_path / "k.key"
    assert main(["keygen", "agent:a1", "--out", str(path)]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["keygen_status"] == "CREATED" and len(report["public_key"]) == 64
    assert oct(os.stat(path).st_mode & 0o777) == "0o600"
    assert main(["keygen", "agent:a1", "--out", str(path)]) == 2
    assert main(["keygen", "nobody", "--out", str(tmp_path / "x.key")]) == 2


def test_a_node_with_the_wrong_key_does_not_start(tmp_path, capsys):
    keys = new_keys()
    (tmp_path / "deployment.json").write_text(json.dumps(deployment_document(keys)))
    write_key(tmp_path / "a1.key", "agent:a2", keys["agent:a2"])
    code = main(["node", "--deployment", str(tmp_path / "deployment.json"), "--agent", "a1",
                 "--key", str(tmp_path / "a1.key")])
    assert code == 2 and json.loads(capsys.readouterr().out)["node_status"] == "INVALID_INPUT"


def test_nodes_and_the_orchestrator_as_processes(tmp_path):
    keys = new_keys()
    (tmp_path / "deployment.json").write_text(json.dumps(deployment_document(keys)))
    for party, key in keys.items():
        write_key(tmp_path / f"{party.replace(':', '-')}.key", party, key)
    deployment = str(tmp_path / "deployment.json")
    nodes = []
    try:
        for agent in AGENTS:
            nodes.append(subprocess.Popen(
                [sys.executable, "-m", "bft_mas", "node", "--deployment", deployment, "--agent", agent,
                 "--key", str(tmp_path / f"agent-{agent}.key"), "--journal", str(tmp_path / f"{agent}.jsonl")],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=SOURCE))
        for process in nodes:
            assert json.loads(process.stdout.readline())["node_status"] == "LISTENING"
        output = tmp_path / "run.json"
        done = subprocess.run([sys.executable, "-m", "bft_mas", "orchestrate", str(ROOT / "examples" / "online" / "bft_f1.json"),
                               "--deployment", deployment, "--key", str(tmp_path / "orchestrator.key"),
                               "--output", str(output)], capture_output=True, text=True, timeout=60, env=SOURCE)
        assert done.returncode == 0, done.stderr
        result = json.loads(output.read_text())
        assert result["run_status"] == "COMPLETED" and result["tasks"][0]["committed"]["output"] == {"sum": 21}
    finally:
        for process in nodes:
            process.send_signal(signal.SIGINT)
    summaries = [json.loads(process.communicate(timeout=10)[0]) for process in nodes]
    assert all(s["node_status"] == "STOPPED" and not s["handler_errors"] for s in summaries)
    sent = sum(s["messages"]["sent"].get("output", 0) for s in summaries)
    assert sent == 12
    journal = [json.loads(line) for line in (tmp_path / "a1.jsonl").read_text().splitlines()]
    assert any(e["event"] == "decided" for e in journal)


def test_one_member_cannot_crowd_out_the_early_messages_of_others(monkeypatch):
    import bft_mas.network.node as node_module

    monkeypatch.setattr(node_module, "MAX_PENDING_PER_SENDER", 3)

    def test(node, cluster):
        for i in range(5):
            node._deliver("agent:a2", {"type": "output", "task": "t", "attempt": f"junk-{i}", "body": {}})
        node._deliver("agent:a3", {"type": "output", "task": "t", "attempt": "junk-x", "body": {}})
        assert (node.pending_from["a2"], node.pending_from["a3"], node.pending_count) == (3, 1, 4)
        dropped = [e for e in node.journal if e["event"] == "message_dropped"]
        assert len(dropped) == 2 and {e["detail"]["sender"] for e in dropped} == {"a2"}
    on_node(test)


@pytest.mark.parametrize("f", [2, 3])
def test_larger_committees_agree_over_tcp(f):
    from online import wide_batch

    n = 3 * f + 1
    agents = tuple(f"a{i}" for i in range(1, n + 1))
    cluster, result = run_cluster(wide_batch(f, deadline_s=5), agents=agents)
    t = result.tasks[0]
    assert result.run_status == "COMPLETED" and t["harness"]["correct"] and t["evidence"]["threshold"] == f + 1
    assert protocol_sent(cluster) == {"output": n * (n - 1), "ranking": n - 1, "pre_prepare": n - 1,
                                      "prepare": (n - 1) ** 2, "commit": n * (n - 1), "reply": n}
    assert len({d[0]["bundle_digest"] for d in decisions(cluster, agents).values()}) == 1
    assert not cluster.errors() and not cluster.rejected()


def test_f_liars_including_the_primary_are_tolerated_at_f2():
    from online import wide_batch

    agents = tuple(f"a{i}" for i in range(1, 8))
    behaviors = {"a1": byz("a1", equivocate_to=("a2", "a3"), equivocate_omit=("a7",), favor=("a1",)),
                 "a2": byz("a2", favor=("a1",), skip=("commit",))}
    cluster, result = run_cluster(wide_batch(2, deadline_s=8, timing={"view_timeout_ms": 500}), agents=agents,
                                  behaviors=behaviors)
    assert result.run_status == "COMPLETED" and result.tasks[0]["harness"]["correct"]
    honest = decisions(cluster, ("a3", "a4", "a5", "a6", "a7"))
    assert len({d[0]["bundle_digest"] for d in honest.values() if d}) == 1
