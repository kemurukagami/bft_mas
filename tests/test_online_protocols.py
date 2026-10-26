"""The networked runtime's `protocols-net-v1` backend (DECISIONS DEC-97, DEC-98): CFT committees run propose, amend,
rate (DESIGN.md section 9.8) between nodes, over the signed transport; BFT committees run rank, then agree as under
`rank-pbft-net-v1`. Nodes use the reference adapter, so runs and checks are instant unless a test slows them."""

import asyncio

import pytest

from bft_mas.domain import InputError
from bft_mas.interfaces.deployment import parse_batch
from bft_mas.network.adapters import ReferenceAdapter
from bft_mas.workloads import canonical_bytes

from online import batch, batch_document, run_cluster

CFT_AGENTS = ("a1", "a2", "a3")
SUM = {"sum": 40}


class Wrong(ReferenceAdapter):
    """Runs the task wrong: the member's output is an incorrect sum."""

    async def execute(self, job):
        return canonical_bytes({"sum": 99}).decode()


class Hung(ReferenceAdapter):
    """Never finishes a run: the member is alive but too slow, so the others replace it."""

    async def execute(self, job):
        await asyncio.sleep(3600)


def cft_batch(**changes):
    return batch("cft_f1", backend="protocols-net-v1", **changes)


def task(result):
    return result.tasks[0]


def test_a_cft_committee_answers_over_the_network():
    cluster, result = run_cluster(cft_batch(), agents=CFT_AGENTS)
    t = task(result)
    assert result.run_status == "COMPLETED" and t["state"] == "SUCCEEDED" and t["agreement_backend"] == "protocols-net-v1"
    assert t["committed"]["output"] == SUM
    # every member reports that it decided (a member cancelled during the cleanup sends its completion again)
    completions = [e for e in result.journal if e["event"] == "completion_received"]
    assert {e["agent_id"] for e in completions} == set(CFT_AGENTS)
    assert {e["detail"]["outcome"] for e in completions} == {"decided"}
    # only the leader ran the task; the followers checked it
    assert len(cluster.events("work_finished")) == 1 and cluster.events("work_finished", "a1")
    sent = cluster.sent()
    assert (sent["ballot"], sent["verdict"], sent["store"], sent["ack"], sent["decided"], sent["reply"]) == (2, 2, 2, 2, 2, 1)
    m = result.memberships[0]
    assert (m["reply_threshold"], m["leaders"]) == (1, ["a1", "a2", "a3"])
    assert not cluster.errors()


def test_a_wrong_leader_output_is_amended_over_the_network():
    cluster, result = run_cluster(cft_batch(), agents=CFT_AGENTS, adapters={"a1": Wrong()})
    t = task(result)
    assert t["state"] == "SUCCEEDED" and t["committed"]["output"] == SUM
    assert cluster.sent()["version"] == 4 and cluster.sent()["rank_request"] == 2


def test_a_leader_that_never_finishes_is_replaced():
    timing = {"leader_wait_ms": 300, "ballot_wait_ms": 300, "ranking_wait_ms": 300, "store_wait_ms": 300}
    data = batch_document("cft_f1", backend="protocols-net-v1")
    data["runtime"]["propose_amend_rate"] = timing
    cluster, result = run_cluster(parse_batch(data), agents=CFT_AGENTS, adapters={"a1": Hung()})
    t = task(result)
    assert t["state"] == "SUCCEEDED" and t["committed"]["output"] == SUM
    took = [e for e in cluster.events("took_over")]
    assert took and took[0]["detail"]["requests"] == ["a2", "a3"]


def test_the_bft_side_runs_as_under_rank_pbft():
    cluster, result = run_cluster(batch("bft_f1", backend="protocols-net-v1"))
    t = task(result)
    assert t["state"] == "SUCCEEDED" and t["agreement_backend"] == "protocols-net-v1"
    assert cluster.sent()["commit"] == 12


@pytest.mark.parametrize("change, path", [
    (lambda r: r.pop("propose_amend_rate"), "runtime"),
    (lambda r: r["propose_amend_rate"].update(store_wait_ms=0), "runtime.propose_amend_rate.store_wait_ms"),
    (lambda r: r.update(agreement_backend="rank-pbft-net-v1"), "runtime.propose_amend_rate"),
])
def test_batch_errors(change, path):
    data = batch_document("cft_f1", backend="protocols-net-v1")
    change(data["runtime"])
    with pytest.raises(InputError) as error:
        parse_batch(data)
    assert error.value.path == path


def test_settings_keep_other_batches_identities():
    assert "propose_amend_rate" not in batch("cft_f1").normalized()["runtime"]
    assert cft_batch().normalized()["runtime"]["propose_amend_rate"]["leader_wait_ms"] == 2000
