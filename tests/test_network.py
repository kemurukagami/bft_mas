"""Region network input, region assignment from coordinates, and the protocol cost model."""

from copy import deepcopy
from dataclasses import replace
from itertools import combinations
from math import floor
import random

from geographiclib.geodesic import Geodesic
import pytest

from bft_mas.candidates import generate
from bft_mas.domain import InputError, Location, Mode, Region
from bft_mas.estimators import ProtocolEstimators
from bft_mas.estimators.geography import nearest_region
from bft_mas.interfaces.scenario import parse_scenario
import oracle
from scenarios import at, region_records


@pytest.mark.parametrize("change,message", [
    (lambda n: n.update(regions=[]), "must not be empty"),
    (lambda n: n["regions"].append(dict(n["regions"][0], location=at("north"))), "duplicate identifiers"),
    (lambda n: n["regions"].append({"name": "north", "location": at("east")}), "two regions share a center"),
    (lambda n: n["regions"][0].pop("location"), "missing fields: location"),
    (lambda n: n["regions"][0].update(population=5), "unknown fields: population"),
    (lambda n: n["regions"][0].update(location="here"), "expected an object"),
    (lambda n: n.update(orchestrator_location="east"), "expected an object"),
    (lambda n: n.pop("orchestrator_location"), "missing fields: orchestrator_location"),
    (lambda n: n["links"].pop(1), "missing links: east-west"),
    (lambda n: n["links"].append(deepcopy(n["links"][1])), "duplicate link: east-west"),
    (lambda n: n["links"][1].update(between=["west", "east", "east"]), "exactly two regions"),
    (lambda n: n["links"][1].update(between=["east"]), "exactly two regions"),
    (lambda n: n["links"][1].update(between=["east", "mars"]), "unknown region"),
    (lambda n: n["links"][1].update(message_price=-1), "expected integer"),
    (lambda n: n["links"][1].update(message_price=1.5), "expected integer"),
    (lambda n: n["links"][1].update(latency_ms=True), "expected integer"),
    (lambda n: n["links"][1].update(distance_m=5), "unknown fields: distance_m"),
])
def test_invalid_network(scenario, change, message):
    data = scenario()
    change(data["network"])
    with pytest.raises(InputError, match=message) as error:
        parse_scenario(data)
    assert error.value.path.startswith("network")


@pytest.mark.parametrize("field,value", [
    ("latitude", -90.01), ("latitude", 90.01),
    ("longitude", -180.01), ("longitude", 180.01),
    ("latitude", True), ("longitude", "1.0"),
    ("latitude", float("nan")), ("longitude", float("inf")),
    ("latitude", None), ("longitude", 10**400),
])
def test_invalid_coordinates(scenario, field, value):
    for target in ("agent", "client", "orchestrator", "region"):
        data = scenario()
        where = {"agent": data["agents"][0]["location"], "client": data["tasks"][0]["client_location"],
                 "orchestrator": data["network"]["orchestrator_location"],
                 "region": data["network"]["regions"][0]["location"]}[target]
        where[field] = value
        with pytest.raises(InputError, match=field):
            parse_scenario(data)


@pytest.mark.parametrize("location", [{"latitude": 0}, {"latitude": 0, "longitude": 0, "altitude": 0}])
def test_coordinate_fields(scenario, location):
    data = scenario()
    data["agents"][0]["location"] = location
    with pytest.raises(InputError, match="fields"):
        parse_scenario(data)


def test_regions_are_derived_from_coordinates(scenario):
    data = scenario("feasible_capacity")
    data["agents"][0]["location"] = {"latitude": 41.9, "longitude": -87.6}       # Chicago: nearer the east center
    data["agents"][1]["location"] = {"latitude": 39.7, "longitude": -105.0}      # Denver: nearer the west center
    data["tasks"][1]["client_location"] = at("west")
    data["network"]["orchestrator_location"] = {"latitude": 37.4, "longitude": -121.9}
    snapshot = parse_scenario(data)
    assert [a.region for a in snapshot.agents] == ["east", "west", "east", "east", "west"]
    assert [t.client_region for t in snapshot.tasks] == ["east", "west"]
    assert snapshot.network.orchestrator_region == "west"
    assert snapshot.agents[0].location == Location(41.9, -87.6)                   # the coordinates are kept


def test_equal_distances_go_to_the_smallest_region_name():
    regions = (Region("beta", Location(0.0, -10.0)), Region("alpha", Location(0.0, 10.0)))
    assert nearest_region(Location(0.0, 0.0), regions) == "alpha"                # exactly between the two centers
    assert nearest_region(Location(0.0, -0.001), regions) == "beta"
    assert nearest_region(Location(0.0, 10.0), regions) == "alpha"


@pytest.mark.parametrize("seed", range(10))
def test_nearest_region_matches_direct_geodesics(seed):
    rng = random.Random(seed)
    point = lambda: Location(rng.uniform(-90, 90), rng.uniform(-180, 180))
    regions = tuple(Region(f"r{i}", point()) for i in range(5))
    for _ in range(20):
        where = point()
        meters = {r.name: floor(Geodesic.WGS84.Inverse(where.latitude, where.longitude, r.location.latitude,
                                                       r.location.longitude)["s12"] + 0.5) for r in regions}
        assert nearest_region(where, regions) == min(meters, key=lambda name: (meters[name], name))


@pytest.mark.parametrize("seed", range(10))
def test_nearest_region_is_exact_when_centers_are_almost_equally_far(seed):
    """North-south and east-west distances differ slightly on the ellipsoid; the shortcut must not decide these."""
    rng = random.Random(seed)
    for _ in range(20):
        where = Location(rng.uniform(-60, 60), rng.uniform(-170, 170))
        step = rng.uniform(0.5, 8.0)
        shift = rng.uniform(-0.03, 0.03) * step                       # up to a few percent apart
        regions = (Region("north", Location(where.latitude + step, where.longitude)),
                   Region("east", Location(where.latitude, where.longitude + step + shift)),
                   Region("south", Location(where.latitude - step - shift / 2, where.longitude)))
        meters = {r.name: floor(Geodesic.WGS84.Inverse(where.latitude, where.longitude, r.location.latitude,
                                                       r.location.longitude)["s12"] + 0.5) for r in regions}
        assert nearest_region(where, regions) == min(meters, key=lambda name: (meters[name], name))


@pytest.mark.parametrize("field,detour_value,same_region_value", [("message_price", 5, 9), ("latency_ms", 41, 81)])
def test_triangle_inequality_is_required(scenario, field, detour_value, same_region_value):
    def with_north():
        data = scenario()
        data["network"]["regions"].append({"name": "north", "location": at("north")})
        data["network"]["links"] += [
            {"between": ["north", "north"], "message_price": 1, "latency_ms": 2},
            {"between": ["north", "east"], "message_price": 2, "latency_ms": 20},
            {"between": ["north", "west"], "message_price": 2, "latency_ms": 20},
        ]
        return data

    parse_scenario(with_north())                                  # east-west 4 and 40 equal the detour: allowed
    data = with_north()
    data["network"]["links"][1][field] = detour_value             # east-west now exceeds the detour through north
    with pytest.raises(InputError, match=f"{field} violates the triangle inequality: east-west exceeds"):
        parse_scenario(data)
    data = scenario()
    data["network"]["links"][0][field] = same_region_value        # east-east exceeds east-west and back
    with pytest.raises(InputError, match=f"{field} violates the triangle inequality: east-east exceeds"):
        parse_scenario(data)


def random_snapshot(scenario, seed):
    """Seven agents over three regions with random metric tables, prices, and execution times."""
    rng = random.Random(seed)
    data = scenario("feasible_capacity")
    position = {"east": 0, "north": rng.randint(0, 6), "west": rng.randint(0, 6)}     # points on a line
    regions = sorted(position)
    data["network"] = {
        "regions": region_records(regions), "orchestrator_location": at(rng.choice(regions)),
        "links": [{"between": [a, b], "message_price": 1 + abs(position[a] - position[b]),
                   "latency_ms": 2 + 10 * abs(position[a] - position[b])}
                  for i, a in enumerate(regions) for b in regions[i:]],
    }
    template = data["agents"][0]
    data["agents"] = [dict(template, agent_id=f"a{i}", public_identity=f"key-{i}", location=at(rng.choice(regions)))
                      for i in range(1, 8)]
    for task in data["tasks"]:
        task["client_location"] = at(rng.choice(regions))
    data["quotes"] = [dict(task_id=t["task_id"], agent_id=a["agent_id"], version=1, compute_cost=rng.randint(0, 20),
                           execution_ms=rng.choice([100, 300, 500]), expires_at="2026-09-28T12:01:00Z")
                      for t in data["tasks"] for a in data["agents"]]
    data["config"]["agreement_ms"] = {"direct": {"0": 0}, "cft": {"0": 20, "1": 50, "2": 80},
                                      "bft": {"0": 40, "1": 100, "2": 160}}
    data["config"]["cost_model"] = "textbook-v1"        # the legacy model; the protocols' are in test_average_pricing
    return parse_scenario(data), rng


@pytest.mark.parametrize("seed", range(25))
def test_estimates_match_message_lists(scenario, seed):
    snapshot, rng = random_snapshot(scenario, seed)
    estimators = ProtocolEstimators(snapshot)
    agents = [a.agent_id for a in snapshot.agents]
    task = next(t for t in snapshot.tasks if t.task_id == "task-1")
    for mode, f in [(Mode.DIRECT, 0), (Mode.CFT, 0), (Mode.BFT, 0), (Mode.CFT, 1), (Mode.BFT, 1),
                    (Mode.CFT, 2), (Mode.BFT, 2)]:
        t = replace(task, fault_tolerance=f)
        size = oracle.SIZE[mode](f)
        members = tuple(sorted(rng.sample(agents, size)))
        for leader in members:
            got = estimators.estimate(t, members, mode, leader)
            want = oracle.committee(snapshot, t, mode, members, leader)
            assert (got.compute_cost, got.orchestration_cost, got.agreement_cost, got.result_cost) == (
                want["compute"], want["orchestration"], want["agreement"], want["result"]), (mode, f, leader)
            assert (got.total_cost, got.actual_agreement_cost, got.actual_total_cost, got.latency_ms) == (
                want["total"], want["actual_agreement"], want["actual_total"], want["latency"]), (mode, f, leader)


@pytest.mark.parametrize("seed", range(25))
def test_bft_bound_never_underestimates_and_is_within_twice(scenario, seed):
    snapshot, rng = random_snapshot(scenario, seed)
    estimators = ProtocolEstimators(snapshot)
    price, _ = oracle.tables(snapshot)
    region = {a.agent_id: a.region for a in snapshot.agents}
    task = next(t for t in snapshot.tasks if t.task_id == "task-1")
    for f in (1, 2):
        n = 3 * f + 1
        members = tuple(sorted(rng.sample(sorted(region), n)))
        pair_sum = sum(price[region[a], region[b]] for a, b in combinations(members, 2))
        estimates = [estimators.estimate(replace(task, fault_tolerance=f), members, Mode.BFT, p) for p in members]
        assert all(e.actual_agreement_cost == 4 * pair_sum for e in estimates)          # independent of the primary
        assert all(e.agreement_cost >= e.actual_agreement_cost for e in estimates)      # never underestimates
        assert n * min(e.agreement_cost for e in estimates) <= 2 * (n - 1) * 4 * pair_sum   # best primary: below 2x


def test_zero_fault_tolerance_modes_cost_the_same(scenario):
    """Under the legacy model; the average model's BFT member also ranks its own output (test_average_pricing)."""
    data = scenario("direct")
    data["tasks"][0]["allowed_modes"] = ["direct", "cft", "bft"]
    data["config"]["cost_model"] = "textbook-v1"
    candidates = generate(parse_scenario(data)).reports[0].candidates
    for agent in ("a1", "a2"):
        own = [c for c in candidates if c.members == (agent,)]
        assert {c.mode for c in own} == set(Mode)
        assert len({c.total_cost for c in own}) == 1 and all(c.agreement_cost == 0 for c in own)
        assert len({c.latency_ms for c in own}) == 3            # only the processing time differs
