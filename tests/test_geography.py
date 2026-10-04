from dataclasses import replace

import pytest

from bft_mas.bootstrap import plan_snapshot
from bft_mas.domain import InputError, Location
from bft_mas.estimators.geography import distance_meters
from bft_mas.interfaces.scenario import parse_scenario


@pytest.mark.parametrize("a,b,meters", [
    ((40, -74), (40, -74), 0),
    ((0, 0), (0, 1), 111319),
    ((0, 179.9), (0, -179.9), 22264),
    ((90, 0), (90, 150), 0),
    ((0, 0), (0, 180), 20003931),
    # GeographicLib's published Wellington--Salamanca example: 19959679.267 m.
    ((-41.32, 174.81), (40.96, -5.50), 19959679),
    ((0, 0), (0, 0.000004), 0),
    ((0, 0), (0, 0.000005), 1),
])
def test_known_geodesics_and_symmetry(a, b, meters):
    assert distance_meters(Location(*a), Location(*b)) == meters
    assert distance_meters(Location(*b), Location(*a)) == meters


@pytest.mark.parametrize("field,value", [
    ("latitude", -90.01), ("latitude", 90.01),
    ("longitude", -180.01), ("longitude", 180.01),
    ("latitude", True), ("longitude", "1.0"),
    ("latitude", float("nan")), ("longitude", float("inf")),
    ("latitude", None), ("longitude", 10**400),
])
def test_invalid_coordinates(scenario, field, value):
    data = scenario()
    data["agents"][0]["location"][field] = value
    with pytest.raises(InputError, match=field):
        parse_scenario(data)


@pytest.mark.parametrize("location", [{"latitude": 0}, {"latitude": 0, "longitude": 0, "altitude": 0}])
def test_coordinate_fields(scenario, location):
    data = scenario()
    data["agents"][0]["location"] = location
    with pytest.raises(InputError, match="fields"):
        parse_scenario(data)


def test_normalization_complete_matrix_and_identity(scenario):
    data = scenario()
    initial = parse_scenario(data)
    assert len(initial.distances) == 6
    assert all(d.agent_a < d.agent_b for d in initial.distances)
    data["agents"][0]["location"] = {"latitude": 0, "longitude": -0.0}
    assert parse_scenario(data).snapshot_id == initial.snapshot_id
    data["agents"][0]["location"] = {"latitude": -90, "longitude": 180}
    assert parse_scenario(data).snapshot_id != initial.snapshot_id


def test_wrong_distance_unit(scenario):
    data = scenario()
    data["config"]["distance_unit"] = "kilometer"
    with pytest.raises(InputError, match="expected meter"):
        parse_scenario(data)


def test_validator_recomputes_coordinates(scenario):
    snapshot = parse_scenario(scenario())
    corrupted = replace(snapshot, distances=tuple(replace(d, value=0) for d in snapshot.distances))
    result = plan_snapshot(corrupted)
    assert not result.accepted
    assert "task-1:DISTANCE_METADATA_MISMATCH" in result.validation.errors
    assert "task-1:CANDIDATE_METADATA_MISMATCH" in result.validation.errors
