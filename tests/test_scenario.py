from copy import deepcopy

import pytest

from bft_mas.domain import InputError, Mode, committee_size
from bft_mas.interfaces.scenario import load_scenario, parse_scenario


@pytest.mark.parametrize("mode,f,size", [(Mode.DIRECT, 0, 1), (Mode.CFT, 0, 1), (Mode.BFT, 0, 1),
                                       (Mode.CFT, 1, 3), (Mode.BFT, 1, 4), (Mode.BFT, 2, 7)])
def test_committee_sizes(mode, f, size):
    assert committee_size(mode, f) == size


@pytest.mark.parametrize("f", [-1, 0.5, True])
def test_invalid_fault_count(f):
    with pytest.raises(ValueError):
        committee_size(Mode.CFT, f)


@pytest.mark.parametrize("section,index,field,value", [
    ("agents", 0, "capacity_slots", -1),
    ("agents", 0, "available_slots", 2),
    ("agents", 0, "available", "yes"),
    ("agents", 0, "skills", ["unknown"]),
    ("agents", 0, "modes", ["raft"]),
    ("agents", 0, "last_heartbeat", "2026-09-28T12:00:01Z"),
    ("tasks", 0, "fault_tolerance", True),
    ("tasks", 0, "fault_tolerance", 1.0),
    ("tasks", 0, "budget", -1),
    ("tasks", 0, "allowed_modes", []),
    ("tasks", 0, "allowed_modes", ["direct", "bft"]),
    ("tasks", 0, "required_skills", ["unknown"]),
    ("tasks", 0, "deadline_at", "2026-09-28T12:00:00Z"),
    ("tasks", 0, "deadline_at", "2026-09-28T12:00:01"),
    ("tasks", 0, "input_digest", "not-a-digest"),
    ("quotes", 0, "compute_cost", True),
    ("quotes", 0, "execution_ms", -1),
    ("quotes", 0, "agent_id", "absent"),
    ("quotes", 0, "task_id", "absent"),
    ("quotes", 0, "communication_costs", {"bft": -1}),
    ("agents", 0, "location", "site-1"),
    ("agents", 0, "location", [0, 0]),
])
def test_invalid_fields(scenario, section, index, field, value):
    data = scenario()
    data[section][index][field] = value
    with pytest.raises(InputError) as error:
        parse_scenario(data)
    assert section in error.value.path


@pytest.mark.parametrize("section", ["agents", "tasks", "quotes"])
def test_duplicate_records(scenario, section):
    data = scenario()
    data[section].append(deepcopy(data[section][0]))
    with pytest.raises(InputError, match="duplicate"):
        parse_scenario(data)


def test_input_distance_table_rejected(scenario):
    data = scenario()
    data["distances"] = []
    with pytest.raises(InputError, match="unknown fields: distances"):
        parse_scenario(data)


@pytest.mark.parametrize("key,value", [("lambda", {"numerator": 1, "denominator": 0}),
                                       ("distance_unit", ""), ("generation_limit", 0),
                                       ("seed", 2**31), ("accept_feasible", 1)])
def test_invalid_configuration(scenario, key, value):
    data = scenario()
    data["config"][key] = value
    with pytest.raises(InputError):
        parse_scenario(data)


def test_unknown_field_and_schema(scenario):
    data = scenario()
    data["tasks"][0]["budjet"] = 1
    with pytest.raises(InputError, match="unknown fields: budjet"):
        parse_scenario(data)
    data = scenario()
    data["schema_version"] = 1
    with pytest.raises(InputError, match="version 2"):
        parse_scenario(data)


@pytest.mark.parametrize("raw", ['{"x": 1, "x": 2}', '{"x": NaN}', '{"x": Infinity}', '{'])
def test_invalid_json(tmp_path, raw):
    path = tmp_path / "bad.json"
    path.write_text(raw)
    with pytest.raises(InputError):
        load_scenario(path)


def test_snapshot_normalizes_order_and_rational_weight(scenario):
    data = scenario()
    expected = parse_scenario(data)
    for key in ("agents", "tasks", "quotes"):
        data[key].reverse()
    for agent in data["agents"]:
        agent["modes"].reverse()
    data["config"]["lambda"] = {"numerator": 2, "denominator": 2000}
    data["planning_time"] = "2026-09-28T08:00:00-04:00"
    assert parse_scenario(data).snapshot_id == expected.snapshot_id
    data["quotes"][0]["version"] += 1
    assert parse_scenario(data).snapshot_id != expected.snapshot_id
