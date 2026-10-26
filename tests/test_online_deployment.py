"""Inputs of the networked runtime (`interfaces/deployment.py`): the deployment, key files, batches,
scripted node behavior, and a deployment on one host."""

import json
import os
import stat

import pytest

from bft_mas.domain import InputError
from bft_mas.interfaces.deployment import (
    agent_ids, key_file_name, load_behavior, load_key, local_deployment, parse_batch, parse_deployment, write_key,
)
from bft_mas.network.crypto import PrivateKey
from bft_mas.network.records import ORCHESTRATOR

from online import batch_document, deployment_document, new_keys


def document():
    return deployment_document(new_keys(("a1", "a2")))


def error(parse, data) -> InputError:
    with pytest.raises(InputError) as caught:
        parse(data)
    return caught.value


def test_a_valid_deployment():
    data = document()
    deployment = parse_deployment(data)
    assert set(deployment.parties) == {ORCHESTRATOR, "agent:a1", "agent:a2"}
    assert deployment.agent_key("a1") == data["agents"][0]["public_key"] and deployment.agent_key("zz") is None
    data["agents"].reverse()
    assert parse_deployment(data) == deployment          # the order of agents does not matter


@pytest.mark.parametrize("change,path", [
    (lambda d: d.update(deployment_schema_version=2), "deployment_schema_version"),
    (lambda d: d.update(extra=1), "$"),
    (lambda d: d.pop("agents"), "$"),
    (lambda d: d["orchestrator"].update(port=0), "orchestrator.port"),
    (lambda d: d["orchestrator"].update(port=70000), "orchestrator.port"),
    (lambda d: d["orchestrator"].update(port=True), "orchestrator.port"),
    (lambda d: d["orchestrator"].update(host=""), "orchestrator.host"),
    (lambda d: d["agents"][0].update(public_key="ab" * 31), "agents[0].public_key"),
    (lambda d: d["agents"][0].update(public_key=d["agents"][0]["public_key"].upper()), "agents[0].public_key"),
    (lambda d: d["agents"][0].update(role="x"), "agents[0]"),
    (lambda d: d["agents"][1].update(agent_id="a1"), "agents"),
    (lambda d: d["agents"][1].update(port=d["agents"][0]["port"]), "agents"),
    (lambda d: d["agents"][1].update(public_key=d["orchestrator"]["public_key"]), "agents"),
])
def test_invalid_deployments(change, path):
    data = document()
    change(data)
    assert error(parse_deployment, data).path == path


def test_key_files(tmp_path):
    keys = new_keys(("a1",))
    deployment = parse_deployment(deployment_document(keys))
    path = tmp_path / "a1.key"
    write_key(path, "agent:a1", keys["agent:a1"])
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
    assert load_key(path, "agent:a1", deployment).public_hex == keys["agent:a1"].public_hex
    with pytest.raises(FileExistsError):
        write_key(path, "agent:a1", keys["agent:a1"])
    with pytest.raises(InputError, match="belongs to agent:a1"):
        load_key(path, ORCHESTRATOR, deployment)
    stranger = tmp_path / "stranger.key"
    write_key(stranger, "agent:a1", PrivateKey.generate())
    assert error(lambda p: load_key(p, "agent:a1", deployment), stranger).path == "key.public_key"
    os.chmod(path, 0o644)
    assert error(lambda p: load_key(p, "agent:a1", deployment), path).path == "key"


@pytest.mark.parametrize("change,path", [
    (lambda d: d.update(public_key="00" * 32), "public_key"),
    (lambda d: d.update(private_key="xyz"), "private_key"),
    (lambda d: d.update(key_schema_version=2), "key_schema_version"),
    (lambda d: d.pop("party"), "$"),
])
def test_invalid_key_files(tmp_path, change, path):
    keys = new_keys(("a1",))
    deployment = parse_deployment(deployment_document(keys))
    target = tmp_path / "k.key"
    write_key(target, "agent:a1", keys["agent:a1"])
    data = json.loads(target.read_text())
    change(data)
    target.write_text(json.dumps(data))
    assert error(lambda p: load_key(p, "agent:a1", deployment), target).path == path


def test_a_valid_batch_and_its_identity():
    batch = parse_batch(batch_document("bft_f1"))
    assert batch.agreement_backend == "rank-pbft-net-v1" and batch.rank_pbft.view_timeout_ms == 1000
    assert batch.batch_id == parse_batch(batch_document("bft_f1")).batch_id
    assert batch.batch_id != parse_batch(batch_document("bft_f1", grace_ms=5)).batch_id
    central = parse_batch(batch_document("cft_f1"))
    assert central.agreement_backend == "central-net-v1" and central.rank_pbft is None


@pytest.mark.parametrize("change,path", [
    (lambda d: d.update(batch_schema_version=2), "batch_schema_version"),
    (lambda d: d["runtime"].update(agreement_backend="rank-pbft-sim-v1"), "runtime.agreement_backend"),
    (lambda d: d["runtime"].pop("rank_pbft"), "runtime"),
    (lambda d: d["runtime"]["rank_pbft"].update(view_timeout_ms=0), "runtime.rank_pbft.view_timeout_ms"),
    (lambda d: d["runtime"]["rank_pbft"].update(ranking_ms=200), "runtime.rank_pbft"),
    (lambda d: d["runtime"].update(faults=[]), "runtime"),
    (lambda d: d["runtime"].update(stop_grace_ms=-1), "runtime.stop_grace_ms"),
    (lambda d: d["inputs"].clear(), "planning.tasks[0].input_ref"),
    (lambda d: d["planning"].update(schema_version=3), "planning.schema_version"),
    (lambda d: d["planning"]["tasks"][0].update(executor="pure-python-v1"), "planning.tasks[0].executor"),
])
def test_invalid_batches(change, path):
    data = batch_document("bft_f1")
    change(data)
    assert error(parse_batch, data).path == path


def test_rank_pbft_settings_only_with_the_protocol_backend():
    data = batch_document("cft_f1")
    data["runtime"]["rank_pbft"] = {"output_wait_ms": 1, "ranking_wait_ms": 1, "view_timeout_ms": 1}
    assert error(parse_batch, data).path == "runtime.rank_pbft"


def test_behavior_files(tmp_path):
    deployment = parse_deployment(document())
    path = tmp_path / "b.json"
    path.write_text(json.dumps({"silent_primary": True, "favor": ["a2"]}))
    behavior = load_behavior(path, "a1", deployment)
    assert behavior.silent_primary and behavior.favor == ("a2",) and behavior.agent_id == "a1"
    for bad, where in (({"favor": ["zz"]}, "$.favor[0]"), ({"lie": True}, "$"), ({}, "$")):
        path.write_text(json.dumps(bad))
        assert error(lambda p: load_behavior(p, "a1", deployment), path).path == where


def test_local_deployment(tmp_path):
    agents = agent_ids(batch_document("bft_f1"))
    assert agents == ["a1", "a2", "a3", "a4"]
    report = local_deployment(agents, tmp_path / "d", "127.0.0.1", 7400)
    data = json.loads((tmp_path / "d" / "deployment.json").read_text())
    deployment = parse_deployment(data)
    assert [e.port for e in (deployment.orchestrator,) + deployment.agents] == [7400, 7401, 7402, 7403, 7404]
    for party, path in report["keys"].items():
        assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
        assert load_key(path, party, deployment).public_hex == deployment.parties[party].public_key
    with pytest.raises(InputError, match="already exists"):
        local_deployment(agents, tmp_path / "d", "127.0.0.1", 7400)
    with pytest.raises(InputError):
        local_deployment(agents, tmp_path / "e", "127.0.0.1", 65533)


def test_key_file_names_are_safe():
    assert key_file_name("agent:a1") == "agent-a1.key" and key_file_name(ORCHESTRATOR) == "orchestrator.key"
    unsafe = key_file_name("agent:../x y")
    assert unsafe.startswith("agent-") and "/" not in unsafe and " " not in unsafe
