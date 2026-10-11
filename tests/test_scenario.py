from copy import deepcopy

import pytest

from bft_mas.domain import InputError, Mode, committee_size
from bft_mas.interfaces.scenario import load_scenario, parse_scenario
from scenarios import at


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
    ("agents", 0, "location", "east"),
    ("agents", 0, "location", [40.0, -75.0]),
    ("agents", 0, "location", {"latitude": 91, "longitude": 0}),
    ("tasks", 0, "fault_tolerance", True),
    ("tasks", 0, "fault_tolerance", 1.0),
    ("tasks", 0, "budget", -1),
    ("tasks", 0, "allowed_modes", []),
    ("tasks", 0, "allowed_modes", ["direct", "bft"]),
    ("tasks", 0, "required_skills", ["unknown"]),
    ("tasks", 0, "deadline_at", "2026-09-28T12:00:00Z"),
    ("tasks", 0, "deadline_at", "2026-09-28T12:00:01"),
    ("tasks", 0, "input_digest", "not-a-digest"),
    ("tasks", 0, "client_location", "east"),
    ("tasks", 0, "client_location", {"latitude": 40.0}),
    ("quotes", 0, "compute_cost", True),
    ("quotes", 0, "execution_ms", -1),
    ("quotes", 0, "agent_id", "absent"),
    ("quotes", 0, "task_id", "absent"),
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


@pytest.mark.parametrize("section,field,value", [
    (None, "distances", []),                                      # schema 2: derived distance table
    ("quotes", "communication_costs", {"bft": 3}),                # schema 2: per-member message fee
    ("agents", "region", "east"),                                 # schema 3: regions are derived, not given
    ("tasks", "client_region", "east"),
    ("network", "orchestrator_region", "east"),
    ("config", "lambda", {"numerator": 1, "denominator": 1000}),  # schema 2: distance weight
    ("config", "distance_unit", "meter"),
])
def test_removed_inputs_are_rejected(scenario, section, field, value):
    data = scenario()
    target = data if section is None else (data[section] if section in ("config", "network") else data[section][0])
    target[field] = value
    with pytest.raises(InputError, match=f"unknown fields: {field}"):
        parse_scenario(data)


@pytest.mark.parametrize("key,value", [
    ("generation_limit", 0), ("seed", 2**31), ("accept_feasible", 1), ("setup_ms", -1),
    ("bound_provenance", "hoped"), ("search", "greedy"), ("search", True),
    ("agreement_ms", {"bft": {"1": -1}}),                          # negative time
    ("agreement_ms", {"bft": {"one": 5}}),                         # fault tolerance is not a number
    ("agreement_ms", {"bft": {"01": 5}}),                          # not canonical
    ("agreement_ms", {"bft": {}}),                                 # empty table
    ("agreement_ms", {"bft": 100}),                                # schema 2 form: one value per mode
    ("agreement_ms", {"paxos": {"1": 5}, "bft": {"1": 5}}),        # unknown mode
    ("agreement_ms", {"direct": {"1": 0}, "bft": {"1": 5}}),       # direct cannot tolerate faults
])
def test_invalid_configuration(scenario, key, value):
    data = scenario()
    data["config"][key] = value
    with pytest.raises(InputError, match="config"):
        parse_scenario(data)


def test_agreement_bound_required_for_each_allowed_mode_and_f(scenario):
    data = scenario()
    data["config"]["agreement_ms"] = {"bft": {"0": 40}}            # the task needs bft at f=1
    with pytest.raises(InputError, match="no entry for mode bft at fault tolerance 1") as error:
        parse_scenario(data)
    assert error.value.path == "tasks[0].allowed_modes"
    data["config"]["agreement_ms"] = {"bft": {"1": 100}}           # modes the batch never uses may be omitted
    assert parse_scenario(data).config.agreement_ms == ((Mode.BFT, ((1, 100),)),)


def test_search_setting(scenario):
    data = scenario()
    del data["config"]["search"]
    default = parse_scenario(data)
    assert default.config.search == "auto"
    data["config"]["search"] = "bounded"
    changed = parse_scenario(data)
    assert changed.config.search == "bounded" and changed.snapshot_id != default.snapshot_id


def test_unknown_field_and_schema(scenario):
    data = scenario()
    data["tasks"][0]["budjet"] = 1
    with pytest.raises(InputError, match="unknown fields: budjet"):
        parse_scenario(data)
    for old in (1, 2, 3):
        data = scenario()
        data["schema_version"] = old
        with pytest.raises(InputError, match="version 4"):
            parse_scenario(data)


@pytest.mark.parametrize("raw", ['{"x": 1, "x": 2}', '{"x": NaN}', '{"x": Infinity}', '{'])
def test_invalid_json(tmp_path, raw):
    path = tmp_path / "bad.json"
    path.write_text(raw)
    with pytest.raises(InputError):
        load_scenario(path)


def test_snapshot_identity_ignores_order_and_timezone(scenario):
    data = scenario("feasible_capacity")
    expected = parse_scenario(data)
    for key in ("agents", "tasks", "quotes"):
        data[key].reverse()
    for agent in data["agents"]:
        agent["modes"].reverse()
    data["network"]["regions"].reverse()
    data["network"]["links"].reverse()
    for link in data["network"]["links"]:
        link["between"].reverse()
    data["planning_time"] = "2026-09-28T08:00:00-04:00"
    assert parse_scenario(data).snapshot_id == expected.snapshot_id


@pytest.mark.parametrize("change", ["quote_version", "link_price", "link_latency", "agent_location",
                                    "client_location", "orchestrator_location", "region_center", "agreement_ms"])
def test_snapshot_identity_tracks_content(scenario, change):
    data = scenario("feasible_capacity")
    expected = parse_scenario(data).snapshot_id
    if change == "quote_version":
        data["quotes"][0]["version"] += 1
    elif change == "link_price":
        data["network"]["links"][1]["message_price"] -= 1
    elif change == "link_latency":
        data["network"]["links"][1]["latency_ms"] -= 1
    elif change == "agent_location":
        data["agents"][0]["location"] = at("west")
    elif change == "client_location":
        data["tasks"][0]["client_location"] = at("west")
    elif change == "orchestrator_location":
        data["network"]["orchestrator_location"] = at("west")
    elif change == "region_center":                 # the same assignments, but a different snapshot
        data["network"]["regions"][0]["location"]["latitude"] += 0.5
    else:
        data["config"]["agreement_ms"]["bft"]["1"] += 1
    assert parse_scenario(data).snapshot_id != expected
