"""Regions from locations: complete-linkage clustering with haversine distances (DECISIONS DEC-41)."""

from copy import deepcopy
from fractions import Fraction
from itertools import combinations
import json
from math import ceil, floor
from pathlib import Path
import random

import numpy as np
import pytest

from bft_mas import clustering
from bft_mas.bootstrap import plan_snapshot, simulate_input
from bft_mas.clustering import central, complete_linkage, haversine_matrix, link_values
from bft_mas.domain import InputError, Location
from bft_mas.estimators.geography import haversine_meters
from bft_mas.interfaces.cli import main
from bft_mas.interfaces.regions import apply_regions, region_settings
from bft_mas.interfaces.scenario import parse_scenario
from bft_mas.interfaces.simulation import parse_simulation
from scenarios import scattered_scenario

ROOT = Path(__file__).resolve().parents[1]
# Neighbors along the coast are 56 to 144 km apart; Boston to Washington is 634 km.
CITIES = {"Washington": (38.91, -77.04), "Baltimore": (39.29, -76.61), "Philadelphia": (39.95, -75.17),
          "New York": (40.71, -74.01), "New Haven": (41.31, -72.92), "Providence": (41.82, -71.41),
          "Boston": (42.36, -71.06)}


def random_sites(seed, most=24):
    rng = random.Random(seed)
    return sorted({(round(rng.uniform(30, 45), 4), round(rng.uniform(-120, -70), 4)) for _ in range(rng.randint(2, most))})


def naive_linkage(d, limit):
    """Merge the two groups whose farthest members are closest, while that distance is within the limit."""
    groups = [[i] for i in range(len(d))]
    while len(groups) > 1:
        height, i, j = min((max(d[a][b] for a in g for b in h), i, j)
                           for (i, g), (j, h) in combinations(enumerate(groups), 2))
        if height > limit:
            break
        groups[i] = sorted(groups[i] + groups[j])
        del groups[j]
    return sorted(groups)


def parties(snapshot):
    """(location, region) of every agent, client, and the orchestrator."""
    return ([(a.location, a.region) for a in snapshot.agents] + [(t.client_location, t.client_region) for t in snapshot.tasks]
            + [(snapshot.network.orchestrator_location, snapshot.network.orchestrator_region)])


def test_haversine_matrix_matches_the_scalar_function():
    sites = sorted(CITIES.values())
    d = haversine_matrix(sites)
    assert (d == d.T).all() and (d.diagonal() == 0).all()
    for i, a in enumerate(sites):
        for j, b in enumerate(sites):
            assert d[i, j] == pytest.approx(haversine_meters(Location(*a), Location(*b)), abs=1e-6)
    boston, washington = sites.index(CITIES["Boston"]), sites.index(CITIES["Washington"])
    assert round(d[boston, washington] / 1000) == 634


@pytest.mark.parametrize("limit_km,expected", [
    (50, [["Washington"], ["Baltimore"], ["Philadelphia"], ["New York"], ["New Haven"], ["Providence"], ["Boston"]]),
    # Each city is within 150 km of the next, but the chain is not merged: a group may be at most 150 km wide.
    (150, [["Washington", "Baltimore"], ["Philadelphia"], ["New York", "New Haven"], ["Providence", "Boston"]]),
    (700, [list(CITIES)]),
])
def test_a_chain_of_cities_is_split_by_width(limit_km, expected):
    sites = sorted(CITIES.values())
    name = {where: city for city, where in CITIES.items()}
    groups = complete_linkage(haversine_matrix(sites), limit_km * 1000)
    assert sorted(sorted(name[sites[i]] for i in g) for g in groups) == sorted(sorted(g) for g in expected)


@pytest.mark.parametrize("seed", range(40))
def test_groups_are_within_the_limit_maximal_and_equal_to_the_naive_method(seed):
    sites = random_sites(seed)
    d = haversine_matrix(sites)
    limit = random.Random(seed).choice([100, 400, 1500, 4000]) * 1000
    groups = complete_linkage(d, limit)
    assert sorted(i for g in groups for i in g) == list(range(len(sites)))
    assert all(d[np.ix_(g, g)].max() <= limit for g in groups)                      # no group is wider than the limit
    assert all(d[np.ix_(g, h)].max() > limit for g, h in combinations(groups, 2))   # and no two could be merged
    assert groups == naive_linkage(d.tolist(), limit)


def test_equal_distances_keep_the_guarantees():
    sites = sorted((float(a), float(b)) for a in range(6) for b in range(6))      # a grid: many ties
    d = haversine_matrix(sites)
    for limit in (120_000, 250_000, 400_000):
        groups = complete_linkage(d, limit)
        assert sorted(i for g in groups for i in g) == list(range(36))
        assert all(d[np.ix_(g, g)].max() <= limit for g in groups)
        assert all(d[np.ix_(g, h)].max() > limit for g, h in combinations(groups, 2))
    assert len(complete_linkage(d, 1)) == 36 and len(complete_linkage(d, 10**8)) == 1


def test_the_center_is_the_location_whose_farthest_member_is_nearest():
    sites = [(0.0, 0.0), (0.0, 1.0), (0.0, 3.0)]
    d = haversine_matrix(sites)
    assert central(d, [0, 1, 2]) == 1                  # farthest member: 3 degrees from either end, 2 from the middle
    assert central(d, [0, 1]) == 0 and central(d, [2]) == 2      # ties go to the lowest index


@pytest.mark.parametrize("seed", range(10))
def test_link_values_cover_every_pair_and_keep_the_triangle_inequality(seed):
    rng = random.Random(seed)
    sites = random_sites(seed, most=40)
    d = haversine_matrix(sites)
    groups = complete_linkage(d, rng.choice([300, 1000]) * 1000)
    settings = region_settings(1, rng.randint(0, 5), rng.choice([0, 0.5, 1, 3.7]), rng.randint(1, 3), rng.choice([0, 1, 2.5]))
    values = link_values(d, groups, settings)
    table = {(a, b): values[min(a, b), max(a, b)] for a in range(len(groups)) for b in range(len(groups))}
    for a, b in table:
        farthest = float(d[np.ix_(groups[a], groups[b])].max())                     # the farthest pair the link serves
        for extra, compare in ((0, "__ge__"), (2, "__le__")):                       # never less, and at most 2 m more
            meters = Fraction(farthest) + extra
            assert getattr(table[a, b][1], compare)(settings.latency_base_ms + ceil(settings.latency_ms_per_100km * meters / 100_000))
            assert getattr(table[a, b][0], compare)(settings.price_base + floor(settings.price_per_1000km * meters / 1_000_000))
        for via in range(len(groups)):
            assert all(table[a, b][k] <= table[a, via][k] + table[via, b][k] for k in (0, 1))


def test_the_example_gets_an_east_and_a_west_region(scenario):
    result, report = apply_regions(scenario("feasible_capacity"), region_settings(150))
    assert report["regions"] == 2 and report["locations"] == 5 and report["moved_locations"] == 0       # agent locations
    west, east = report["region_list"]                                             # named from west to east
    assert (west["name"], west["agents"], west["clients"], west["orchestrator"], west["radius_km"]) == ("r01", 1, 0, False, 0.0)
    assert (east["name"], east["agents"], east["clients"], east["orchestrator"]) == ("r02", 4, 2, True)
    assert 0 < east["radius_km"] <= east["width_km"] <= 150
    # Both clients and the orchestrator sit among the east agents, so mapping them there understates nothing.
    assert (report["farthest_client_km"], report["orchestrator_km"]) == pytest.approx((3.745, 1.401), abs=0.001)
    assert report["largest_understatement_ms"] == 0
    links = {tuple(link["between"]): (link["message_price"], link["latency_ms"]) for link in result["network"]["links"]}
    # Within a region the base price. The farthest east-west pair is about 4,060 km apart: four whole
    # price steps and 41 ms, rounded up, on top of the bases.
    assert links == {("r01", "r01"): (1, 2), ("r01", "r02"): (5, 43), ("r02", "r02"): (1, 3)}
    planning = plan_snapshot(parse_scenario(result))
    # The BFT task stays in the east at 127; the direct task uses the west agent, now 5 credits per message away.
    assert planning.accepted and planning.solver.plan.objective.planned_cost == 127 + 27


@pytest.mark.parametrize("seed", range(8))
def test_derived_regions_are_valid_and_match_the_planners_assignment(scenario, seed):
    limit_km = [60, 150, 400, 1500][seed % 4]
    data = scattered_scenario(scenario, sites=7, agents=40, seed=seed)
    with pytest.raises(InputError):
        parse_scenario(data)                                                       # no regions or links yet
    settings = region_settings(limit_km)
    result, report = apply_regions(data, settings)
    snapshot = parse_scenario(result)                                              # complete links, triangle inequality
    center = {r.name: r.location for r in snapshot.network.regions}
    links = {(l.region_a, l.region_b): l for l in snapshot.network.links}
    assert report["regions"] == len(center) and sum(r["agents"] for r in report["region_list"]) == 40
    assert sum(r["clients"] for r in report["region_list"]) == 3 and sum(r["orchestrator"] for r in report["region_list"]) == 1
    agents = [(a.location, a.region) for a in snapshot.agents]
    radius = {name: 0.0 for name in center}
    for where, region in agents:
        radius[region] = max(radius[region], haversine_meters(where, center[region]))
    # Each agent is within the limit of its center, up to the sphere's sub-1% difference from WGS84.
    assert max(radius.values()) <= limit_km * 1000 * 1.01
    assert report["largest_radius_km"] == pytest.approx(max(radius.values()) / 1000, abs=0.002)
    assert {r["name"]: r["radius_km"] for r in report["region_list"]} == pytest.approx(
        {name: value / 1000 for name, value in radius.items()}, abs=0.002)

    def needed(a, b):
        return settings.latency_base_ms + ceil(settings.latency_ms_per_100km * Fraction(haversine_meters(a, b)) / 100_000)

    # No link understates the distance-based latency or price of any two agents it serves.
    for (a, region_a), (b, region_b) in combinations(agents, 2):
        link = links[min(region_a, region_b), max(region_a, region_b)]
        assert link.latency_ms >= needed(a, b)
        assert link.message_price >= settings.price_base + floor(
            settings.price_per_1000km * Fraction(haversine_meters(a, b)) / 1_000_000)
    # Clients and the orchestrator take their nearest region's values; the report gives the largest shortfall
    # on a leg between one of them and an agent, and how far they are from their centers.
    mapped = [(t.client_location, t.client_region) for t in snapshot.tasks]
    orchestrator = (snapshot.network.orchestrator_location, snapshot.network.orchestrator_region)
    shortfall = max(needed(p, a) - links[min(region_p, region_a), max(region_p, region_a)].latency_ms
                    for p, region_p in mapped + [orchestrator] for a, region_a in agents)
    assert report["largest_understatement_ms"] == max(0, shortfall)
    assert report["farthest_client_km"] == pytest.approx(
        max(haversine_meters(p, center[region]) for p, region in mapped) / 1000, abs=0.002)
    assert report["orchestrator_km"] == pytest.approx(haversine_meters(orchestrator[0], center[orchestrator[1]]) / 1000, abs=0.002)


def test_a_location_can_end_up_in_another_cluster_s_region(scenario):
    """The planner assigns each party to its nearest center, which need not be its cluster's."""
    data = scattered_scenario(scenario, agents=4, tasks=1)
    here = {"latitude": 0.0, "longitude": 0.0}
    data["network"]["orchestrator_location"], data["tasks"][0]["client_location"] = here, here
    for agent, longitude in zip(data["agents"], (0.0, 0.54, 0.9, 1.17)):            # 0, 60, 100, and 130 km along the equator
        agent["location"] = {"latitude": 0.0, "longitude": longitude}
    result, report = apply_regions(data, region_settings(100))
    # Clusters {0, 60 km} and {100, 130 km}, centers at 0 and 100 km; the agent at 60 km is nearer to the second.
    assert report["regions"] == 2 and report["moved_locations"] == 1
    assert [(r["locations"], r["agents"]) for r in report["region_list"]] == [(1, 1), (3, 3)]
    assert report["region_list"][1]["radius_km"] == pytest.approx(40.03, abs=0.01)
    assert report["region_list"][1]["width_km"] == pytest.approx(70.05, abs=0.01)
    snapshot = parse_scenario(result)
    assert [a.region for a in snapshot.agents] == ["r01", "r02", "r02", "r02"]


def test_clients_and_the_orchestrator_do_not_shape_the_regions(scenario):
    """Only agents are clustered (DEC-42): a client or the orchestrator is mapped to its nearest center."""
    data = scattered_scenario(scenario, sites=5, agents=30, seed=4)
    data["config"]["search"] = "bounded"                                                    # keeps the final planning check fast
    result, report = apply_regions(data, region_settings(150))
    far = deepcopy(data)
    far["tasks"][0]["client_location"] = {"latitude": -30.0, "longitude": 140.0}            # no agent within 10,000 km
    far["network"]["orchestrator_location"] = {"latitude": 60.0, "longitude": 100.0}
    moved, moved_report = apply_regions(far, region_settings(150))
    assert moved["network"]["regions"] == result["network"]["regions"]                      # no new region,
    assert moved["network"]["links"] == result["network"]["links"]                          # and the same link values
    assert moved_report["region_list"] == [dict(r, clients=m["clients"], orchestrator=m["orchestrator"])
                                           for r, m in zip(report["region_list"], moved_report["region_list"])]
    assert sum(r["clients"] for r in moved_report["region_list"]) == 3
    assert moved_report["farthest_client_km"] > 10_000 and moved_report["orchestrator_km"] > 5_000
    # The far client's region is priced for its agents, so the client's own legs are understated, and reported.
    assert report["largest_understatement_ms"] <= 1 < 100 < moved_report["largest_understatement_ms"]
    assert plan_snapshot(parse_scenario(moved)).accepted


def test_the_result_does_not_depend_on_input_order_and_is_stable(scenario):
    data = scattered_scenario(scenario, sites=5, agents=25, seed=3)
    result, report = apply_regions(data, region_settings(200))
    shuffled = deepcopy(data)
    random.Random(0).shuffle(shuffled["agents"])
    shuffled["tasks"].reverse()
    assert apply_regions(shuffled, region_settings(200))[0]["network"] == result["network"]
    again, report_again = apply_regions(result, region_settings(200))              # existing regions are ignored
    assert again == result and report_again == report
    assert data["network"] == {"orchestrator_location": data["network"]["orchestrator_location"]}      # input untouched


def test_all_parties_in_one_place_give_one_region_at_the_base_values(scenario):
    data = scenario("bft_f1")
    spot = data["network"]["orchestrator_location"]
    for agent in data["agents"]:
        agent["location"] = spot
    data["tasks"][0]["client_location"] = spot
    result, report = apply_regions(data, region_settings(1, latency_base_ms=7, price_base=3))
    assert report["regions"] == 1 and report["largest_width_km"] == 0 and report["largest_latency_overestimate_ms"] == 0
    assert result["network"]["links"] == [{"between": ["r01", "r01"], "message_price": 3, "latency_ms": 7}]


def test_bounded_search_plans_on_derived_regions(scenario):
    data = scattered_scenario(scenario, sites=6, agents=60, tasks=4, f=2, seed=5)
    data["config"]["search"] = "bounded"
    result, report = apply_regions(data, region_settings(150))
    planning = plan_snapshot(parse_scenario(result))
    assert report["regions"] >= 2
    assert (planning.planning_status, planning.reason, planning.validation.valid) == ("PLANNED", "BOUNDED_SEARCH", True)


@pytest.mark.parametrize("arguments,path", [
    (dict(max_width_km=0), "regions.max_width_km"),
    (dict(max_width_km=-5), "regions.max_width_km"),
    (dict(max_width_km=True), "regions.max_width_km"),
    (dict(max_width_km=float("inf")), "regions.max_width_km"),
    (dict(max_width_km=100, latency_base_ms=-1), "regions.latency_base_ms"),
    (dict(max_width_km=100, latency_base_ms=1.5), "regions.latency_base_ms"),
    (dict(max_width_km=100, latency_ms_per_100km=-1), "regions.latency_ms_per_100km"),
    (dict(max_width_km=100, price_per_1000km=float("nan")), "regions.price_per_1000km"),
    (dict(max_width_km=100, price_base=0), "regions.price_base"),                  # prices that grow need a base
    (dict(max_width_km=100, max_regions=0), "regions.max_regions"),
])
def test_settings_errors(arguments, path):
    with pytest.raises(InputError) as error:
        region_settings(**arguments)
    assert error.value.path == path


def test_free_messages_are_allowed():
    assert region_settings(100, price_base=0, price_per_1000km=0).price_base == 0


def test_limits_on_regions_and_locations(scenario, monkeypatch):
    data = scattered_scenario(scenario, sites=6, agents=30, seed=2)
    with pytest.raises(InputError, match="regions exceed the limit of 2") as error:
        apply_regions(data, region_settings(50, max_regions=2))
    assert error.value.path == "regions.max_regions"
    monkeypatch.setattr("bft_mas.interfaces.regions.MAX_SITES", 10)
    with pytest.raises(InputError, match="distinct agent locations"):
        apply_regions(data, region_settings(50))
    assert clustering.MAX_SITES == 8000


@pytest.mark.parametrize("change,path", [
    (lambda d: d["agents"][0].pop("location"), "agents[0]"),
    (lambda d: d["agents"][1]["location"].update(latitude=91), "agents[1].location.latitude"),
    (lambda d: d["tasks"][0].update(client_location="east"), "tasks[0].client_location"),
    (lambda d: d["network"].pop("orchestrator_location"), "network"),
    (lambda d: d["network"].update(region="east"), "network"),
    (lambda d: d.pop("agents"), "$"),
    (lambda d: d.update(agents=[]), "agents"),                                      # regions come from agents
    (lambda d: d["tasks"][0].update(budget=-1), "tasks[0].budget"),               # found when the result is re-validated
])
def test_input_errors_are_reported_with_paths(scenario, change, path):
    data = scenario("feasible_capacity")
    change(data)
    with pytest.raises(InputError) as error:
        apply_regions(data, region_settings(150))
    assert error.value.path == path


def test_envelope_gets_regions_and_still_runs(envelope):
    data = envelope("bft_f1")
    result, report = apply_regions(data, region_settings(150))
    assert report["regions"] == 1 and result["simulation"] == data["simulation"] and result["inputs"] == data["inputs"]
    assert [r["name"] for r in result["planning"]["network"]["regions"]] == ["r01"]
    run = simulate_input(parse_simulation(result))
    assert run.run_status == "COMPLETED"
    data["planning"]["agents"][0]["location"]["longitude"] = 500
    with pytest.raises(InputError) as error:
        apply_regions(data, region_settings(150))
    assert error.value.path == "planning.agents[0].location.longitude"


def test_envelope_that_names_the_old_regions_is_rejected(envelope):
    data = envelope("bft_f1")
    data["simulation"]["link_latency_ms"] = [{"between": ["east", "east"], "latency_ms": 9}]
    with pytest.raises(InputError) as error:
        apply_regions(data, region_settings(150))
    assert error.value.path == "simulation.link_latency_ms[0].between"


def test_regions_command(tmp_path, capsys):
    source = ROOT / "examples" / "feasible_capacity.json"
    output = tmp_path / "regioned.json"
    assert main(["regions", str(source), "--max-width-km", "150", "--output", str(output)]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["regions_status"] == "DERIVED" and printed["document"] is None and printed["report"]["regions"] == 2
    expected, _ = apply_regions(json.loads(source.read_text()), region_settings(150))
    assert json.loads(output.read_text()) == expected
    assert main(["plan", str(output)]) == 0
    capsys.readouterr()
    assert main(["regions", str(source), "--max-width-km", "5000", "--price-per-1000km", "0", "--latency-base-ms", "4"]) == 0
    printed = json.loads(capsys.readouterr().out)
    # One region about 4,055 km wide: 4 ms plus 41 ms for its farthest pair, and no price steps at a zero rate.
    assert printed["document"]["network"]["links"] == [{"between": ["r01", "r01"], "message_price": 1, "latency_ms": 45}]
    assert printed["report"]["largest_width_km"] == pytest.approx(4055.5, abs=0.1)
    assert main(["regions", str(source), "--max-width-km", "150", "--output", str(source)]) == 2      # never overwrite the input
    assert main(["regions", str(source), "--max-width-km", "0"]) == 2
    assert json.loads(capsys.readouterr().out.splitlines()[-1])["error"]["path"] == "regions.max_width_km"
    assert main(["regions", str(tmp_path / "missing.json"), "--max-width-km", "150"]) == 5
    assert json.loads(capsys.readouterr().out)["regions_status"] == "ERROR"
