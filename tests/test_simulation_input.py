import json

import pytest

from bft_mas.domain import InputError
from bft_mas.interfaces.simulation import load_simulation, parse_simulation
from bft_mas.simulation.records import Crash, Inject, MessageFault, Partition
from bft_mas.workloads import digest


def error_path(data):
    with pytest.raises(InputError) as error:
        parse_simulation(data)
    return error.value.path


@pytest.mark.parametrize("name", ["direct", "cft_f1", "bft_f1", "math_bft", "code_cft", "priced_batch"])
def test_examples_parse(envelope, name):
    sim = parse_simulation(envelope(name))
    assert sim.simulation_schema_version == 1 and sim.agreement_backend == "central-sim-v1"
    assert sim.planning.schema_version == 4 and len(sim.simulation_id) == 64


def test_defaults_and_normalized_form(envelope):
    data = envelope()
    data["simulation"] = {}
    sim = parse_simulation(data)
    assert (sim.planning_delay_ms, sim.stop_grace_ms, sim.faults, sim.execution_ms) == (0, 0, (), ())
    normalized = sim.normalized()
    assert normalized["planning_snapshot_id"] == sim.planning.snapshot_id
    assert "seed" not in normalized["simulation"]          # dropped until randomness exists (DEC-36)


@pytest.mark.parametrize("change,path", [
    (lambda d: d.update(simulation_schema_version=2), "simulation_schema_version"),
    (lambda d: d.update(simulation_schema_version=True), "simulation_schema_version"),
    (lambda d: d.update(extra=1), "$"),
    (lambda d: d.pop("inputs"), "$"),
    (lambda d: d["simulation"].update(seed=0), "simulation"),
    (lambda d: d["simulation"].update(planning_delay_ms=-1), "simulation.planning_delay_ms"),
    (lambda d: d["simulation"].update(stop_grace_ms=True), "simulation.stop_grace_ms"),
    (lambda d: d["simulation"].update(agreement_backend="pbft"), "simulation.agreement_backend"),
    (lambda d: d["planning"].update(schema_version=3), "planning.schema_version"),
    (lambda d: d["planning"]["tasks"][0].update(budget=-1), "planning.tasks[0].budget"),
])
def test_envelope_errors(envelope, change, path):
    data = envelope()
    change(data)
    assert error_path(data) == path


def test_executor_policy_and_inputs_are_resolved_before_planning(envelope):
    data = envelope()
    data["planning"]["tasks"][0]["executor"] = "pure-python-v1"          # a declaration, not an alias
    assert error_path(data) == "planning.tasks[0].executor"
    data = envelope()
    data["planning"]["tasks"][0]["result_policy"] = "exact-v1"
    assert error_path(data) == "planning.tasks[0].result_policy"
    data = envelope()
    data["planning"]["tasks"][0]["input_ref"] = "inline:42"
    assert error_path(data) == "planning.tasks[0].input_ref"
    data = envelope()
    data["inputs"]["artifact:bft_f1-input"]["values"].append(7)          # payload no longer matches the digest
    assert error_path(data) == "planning.tasks[0].input_digest"
    data = envelope()
    data["inputs"]["artifact:bft_f1-input"]["values"][0] = True
    assert error_path(data) == "inputs.artifact:bft_f1-input.values[0]"
    data = envelope()
    data["inputs"]["artifact:unused"] = {"values": []}
    assert error_path(data) == "inputs"
    data = envelope()
    data["inputs"]["file:/etc/passwd"] = {"values": []}
    assert error_path(data) == "inputs"


def test_overrides(envelope):
    data = envelope()
    data["simulation"].update(
        execution_ms=[{"task_id": "task-1", "agent_id": "a2", "duration_ms": 0}],
        link_latency_ms=[{"between": ["west", "east"], "latency_ms": 9}], collector_ms={"bft": 0})
    sim = parse_simulation(data)
    assert sim.execution_ms[0].duration_ms == 0
    assert (sim.link_latency_ms[0].region_a, sim.link_latency_ms[0].region_b) == ("east", "west")
    for key, value, path in [
        ("execution_ms", [{"task_id": "task-9", "agent_id": "a1", "duration_ms": 1}], "simulation.execution_ms[0].task_id"),
        ("execution_ms", [{"task_id": "task-1", "agent_id": "a1", "duration_ms": -1}], "simulation.execution_ms[0].duration_ms"),
        ("execution_ms", [{"task_id": "task-1", "agent_id": "a1", "duration_ms": 1}] * 2, "simulation.execution_ms"),
        ("link_latency_ms", [{"between": ["east", "north"], "latency_ms": 1}], "simulation.link_latency_ms[0].between"),
        ("link_latency_ms", [{"between": ["east"], "latency_ms": 1}], "simulation.link_latency_ms[0].between"),
        ("collector_ms", {"raft": 1}, "simulation.collector_ms"),
        ("collector_ms", {"bft": 1.5}, "simulation.collector_ms.bft"),
    ]:
        data = envelope()
        data["simulation"][key] = value
        assert error_path(data) == path, (key, value)


def test_fault_records(envelope):
    data = envelope()
    data["simulation"]["faults"] = [
        {"id": "z", "kind": "crash", "agent_id": "a2", "at_ms": 0},
        {"id": "b", "kind": "inject", "task_id": "task-1", "agent_id": "a1", "at_ms": 5, "output": "",
         "claimed": {"epoch": "1", "sender": ["a2"]}},
        {"id": "c", "kind": "duplicate", "message": {"type": "request", "task_id": "task-1", "agent_id": "a1"},
         "copies": 2},
        {"id": "d", "kind": "partition", "links": [{"from": "agent:a1", "to": "collector:task-1"}],
         "start_ms": 0, "end_ms": 10},
        {"id": "e", "kind": "drop", "message": {"type": "decision", "task_id": "task-1", "occurrence": 1}},
        {"id": "f", "kind": "silent", "task_id": "task-1", "agent_id": "a3"},
        {"id": "g", "kind": "result", "task_id": "task-1", "agent_id": "a4", "messages": [{"output": "{}"}]},
        {"id": "h", "kind": "cancel", "task_id": "task-1", "at_ms": 3},
        {"id": "i", "kind": "delay", "message": {"type": "completion", "task_id": "task-1", "agent_id": "a1"},
         "extra_ms": 4},
    ]
    faults = parse_simulation(data).faults
    assert [f.fault_id for f in faults] == ["b", "c", "d", "e", "f", "g", "h", "i", "z"]
    assert isinstance(faults[0], Inject) and dict(faults[0].message.claimed) == {"epoch": "1", "sender": ["a2"]}
    assert isinstance(faults[1], MessageFault) and faults[1].copies == 2 and faults[1].after_ms == 0
    assert isinstance(faults[2], Partition) and faults[2].links == (("agent:a1", "collector:task-1"),)
    assert faults[3].selector.agent_id is None and faults[3].selector.occurrence == 1
    assert isinstance(faults[-1], Crash)


@pytest.mark.parametrize("fault,path", [
    ({"id": "x", "kind": "explode"}, "simulation.faults[0].kind"),
    ({"id": "x", "kind": "crash", "agent_id": "a1"}, "simulation.faults[0]"),
    ({"id": "x", "kind": "crash", "agent_id": "a9", "at_ms": 0}, "simulation.faults[0].agent_id"),
    ({"id": "x", "kind": "crash", "agent_id": "a1", "at_ms": -5}, "simulation.faults[0].at_ms"),
    ({"id": "x", "kind": "crash", "agent_id": "a1", "at_ms": 0, "probability": 0.5}, "simulation.faults[0]"),
    ({"id": "x", "kind": "result", "task_id": "task-1", "agent_id": "a1", "messages": []}, "simulation.faults[0].messages"),
    ({"id": "x", "kind": "result", "task_id": "task-1", "agent_id": "a1", "messages": [{"output": 5}]},
     "simulation.faults[0].messages[0].output"),
    ({"id": "x", "kind": "inject", "task_id": "task-1", "agent_id": "a1", "at_ms": 0, "output": "{}",
      "claimed": {"stopped": True}}, "simulation.faults[0].claimed"),
    ({"id": "x", "kind": "drop", "message": {"type": "decision", "task_id": "task-1", "agent_id": "a1"}},
     "simulation.faults[0].message.agent_id"),
    ({"id": "x", "kind": "drop", "message": {"type": "result", "task_id": "task-1"}}, "simulation.faults[0].message"),
    ({"id": "x", "kind": "drop", "message": {"type": "vote", "task_id": "task-1", "agent_id": "a1"}},
     "simulation.faults[0].message.type"),
    ({"id": "x", "kind": "drop", "message": {"type": "result", "task_id": "task-1", "agent_id": "a1", "occurrence": 0}},
     "simulation.faults[0].message.occurrence"),
    ({"id": "x", "kind": "duplicate", "message": {"type": "result", "task_id": "task-1", "agent_id": "a1"}, "copies": 0},
     "simulation.faults[0].copies"),
    ({"id": "x", "kind": "partition", "links": [{"from": "orchestrator", "to": "collector:task-1"}],
      "start_ms": 0, "end_ms": 1}, "simulation.faults[0].links[0]"),
    ({"id": "x", "kind": "partition", "links": [{"from": "agent:a1", "to": "agent:a2"}],
      "start_ms": 0, "end_ms": 1}, "simulation.faults[0].links[0]"),
    ({"id": "x", "kind": "partition", "links": [{"from": "agent:a1", "to": "collector:task-9"}],
      "start_ms": 0, "end_ms": 1}, "simulation.faults[0].links[0].to"),
    ({"id": "x", "kind": "partition", "links": [{"from": "agent:a1", "to": "orchestrator"}],
      "start_ms": 5, "end_ms": 5}, "simulation.faults[0].end_ms"),
])
def test_fault_errors(envelope, fault, path):
    data = envelope()
    data["simulation"]["faults"] = [fault]
    assert error_path(data) == path


def test_duplicate_fault_ids(envelope):
    data = envelope()
    data["simulation"]["faults"] = [{"id": "x", "kind": "crash", "agent_id": "a1", "at_ms": 0}] * 2
    assert error_path(data) == "simulation.faults"


def test_identity_ignores_order_and_tracks_content(envelope):
    data = envelope()
    data["simulation"]["faults"] = [{"id": "b", "kind": "crash", "agent_id": "a2", "at_ms": 0},
                                    {"id": "a", "kind": "cancel", "task_id": "task-1", "at_ms": 9}]
    data["simulation"]["execution_ms"] = [{"task_id": "task-1", "agent_id": "a2", "duration_ms": 1},
                                          {"task_id": "task-1", "agent_id": "a1", "duration_ms": 2}]
    base = parse_simulation(data).simulation_id
    reordered = json.loads(json.dumps(data))
    for key in ("faults", "execution_ms"):
        reordered["simulation"][key].reverse()
    for key in ("agents", "quotes"):
        reordered["planning"][key].reverse()
    assert parse_simulation(reordered).simulation_id == base
    changed = json.loads(json.dumps(data))
    changed["simulation"]["faults"][0]["at_ms"] = 1
    assert parse_simulation(changed).simulation_id != base
    changed = json.loads(json.dumps(data))
    changed["inputs"]["artifact:bft_f1-input"]["values"].reverse()      # array order is preserved
    changed["planning"]["tasks"][0]["input_digest"] = digest(changed["inputs"]["artifact:bft_f1-input"])
    assert parse_simulation(changed).simulation_id != base


def test_load_rejects_duplicate_keys(tmp_path, envelope):
    path = tmp_path / "sim.json"
    path.write_text(json.dumps(envelope())[:-1] + ', "inputs": {}}')
    with pytest.raises(InputError, match="duplicate JSON key"):
        load_simulation(path)
