"""Scenario builders shared by the tests."""

from copy import deepcopy
import random

# Region centers used by the examples (east, west) and by tests that add a third region.
CENTERS = {"east": {"latitude": 40.0, "longitude": -75.0}, "west": {"latitude": 37.0, "longitude": -122.0},
           "north": {"latitude": 60.0, "longitude": -100.0}}


def at(region):
    """A location exactly at a region's center, so that it is assigned to that region."""
    return dict(CENTERS[region])


def region_records(names):
    return [{"name": name, "location": at(name)} for name in names]


def judged(quotes, seed, top=20):
    """Every quote with a check and a ranking (the average-case cost model prices them), drawn from a stream of their
    own so that the builders' other draws are unchanged."""
    rng = random.Random(f"judgments-{seed}")
    for quote in quotes:
        quote.update(check_ms=rng.choice([20, 50]), check_cost=rng.randint(0, max(1, top // 4)),
                     ranking_ms=rng.choice([20, 50]), ranking_cost=rng.randint(0, max(1, top // 4)))
    return quotes


def random_scenario(scenario, seed, prices=(0, 20)):
    """Six agents over three regions; one to three tasks; random tables, prices, budgets, and deadlines."""
    rng = random.Random(seed)
    data = scenario("feasible_capacity")
    position = {"east": 0, "north": rng.randint(0, 5), "west": rng.randint(0, 5)}     # points on a line
    regions = sorted(position)
    data["network"] = {
        "regions": region_records(regions), "orchestrator_location": at(rng.choice(regions)),
        "links": [{"between": [a, b], "message_price": 1 + abs(position[a] - position[b]),
                   "latency_ms": 2 + 10 * abs(position[a] - position[b])}
                  for i, a in enumerate(regions) for b in regions[i:]],
    }
    data["tasks"] = [deepcopy(data["tasks"][0]) for _ in range(rng.randint(1, 3))]
    for index, task in enumerate(data["tasks"]):
        task["task_id"] = f"t{index}"
        task["fault_tolerance"] = rng.randint(0, 1)
        task["allowed_modes"] = (rng.choice([["cft"], ["bft"], ["cft", "bft"]]) if task["fault_tolerance"]
                                 else rng.sample(["direct", "cft", "bft"], rng.randint(1, 3)))
        task["budget"] = rng.randint(40, 250)
        task["client_location"] = at(rng.choice(regions))
        task["deadline_at"] = rng.choice(["2026-09-28T12:00:00.450Z", "2026-09-28T12:00:00.700Z", "2026-09-28T12:00:01Z"])
    data["agents"] = [dict(data["agents"][0], agent_id=f"a{i}", public_identity=f"key-{i}") for i in range(1, 7)]
    for agent in data["agents"]:
        agent["available_slots"] = int(rng.random() < 0.8)
        agent["modes"] = [m for m in ("direct", "cft", "bft") if rng.random() < 0.8] or ["bft"]
        agent["location"] = at(rng.choice(regions))
        agent["skills"] = [] if rng.random() < 0.1 else ["compute"]
    data["quotes"] = judged([dict(task_id=t["task_id"], agent_id=a["agent_id"], version=1,
                                  compute_cost=rng.randint(*prices), execution_ms=rng.choice([100, 300]),
                                  expires_at="2026-09-28T12:01:00Z")
                             for t in data["tasks"] for a in data["agents"]], seed, prices[1])
    return data


def large_scenario(scenario, agents=40, tasks=3, f=2, regions=4, seed=1, modes=("bft",)):
    """A batch far beyond the default generation limit: C(40, 7) is about 18.6 million per task."""
    rng = random.Random(seed)
    data = scenario("feasible_capacity")
    names = [f"r{i}" for i in range(regions)]
    center = {name: {"latitude": 0.0, "longitude": 10.0 * i} for i, name in enumerate(names)}
    data["network"] = {
        "regions": [{"name": name, "location": center[name]} for name in names],
        "orchestrator_location": center[names[0]],
        "links": [{"between": [a, b], "message_price": 1 + abs(i - j), "latency_ms": 2 + 10 * abs(i - j)}
                  for i, a in enumerate(names) for j, b in enumerate(names) if i <= j],
    }
    data["agents"] = [dict(data["agents"][0], agent_id=f"a{i:03}", public_identity=f"key-{i}",
                           location=center[rng.choice(names)], available_slots=1) for i in range(agents)]
    task = data["tasks"][0]
    data["tasks"] = [dict(task, task_id=f"t{i}", fault_tolerance=f, allowed_modes=list(modes), budget=10**6,
                          client_location=center[rng.choice(names)], deadline_at="2026-09-28T12:00:02Z")
                     for i in range(tasks)]
    data["quotes"] = judged([dict(task_id=t["task_id"], agent_id=a["agent_id"], version=1,
                                  compute_cost=rng.randint(5, 50), execution_ms=rng.choice([100, 300, 500]),
                                  expires_at="2026-09-28T12:01:00Z")
                             for t in data["tasks"] for a in data["agents"]], seed, 50)
    data["config"]["agreement_ms"] = {"cft": {str(f): 50}, "bft": {str(f): 100}}
    return data


def scattered_scenario(scenario, sites=6, agents=30, tasks=3, f=1, seed=1, spread_km=20.0, modes=("cft", "bft")):
    """Agents scattered within `spread_km` of unevenly sized sites, with no regions or links yet:
    the input of `bft-mas regions`. Site k is chosen with weight 1 / (k + 1)."""
    rng = random.Random(seed)
    data = scenario("feasible_capacity")
    centers = [(rng.uniform(28.0, 48.0), rng.uniform(-120.0, -72.0)) for _ in range(sites)]

    def near(k):
        lat, lon = centers[k]
        return {"latitude": round(lat + rng.uniform(-spread_km, spread_km) / 111.2, 5),
                "longitude": round(lon + rng.uniform(-spread_km, spread_km) / 85.0, 5)}

    def site():
        return rng.choices(range(sites), weights=[1 / (k + 1) for k in range(sites)])[0]

    data["network"] = {"orchestrator_location": near(0)}
    data["agents"] = [dict(data["agents"][0], agent_id=f"a{i:04}", public_identity=f"key-{i}", location=near(site()),
                           available_slots=1) for i in range(agents)]
    task = data["tasks"][0]
    data["tasks"] = [dict(task, task_id=f"t{i}", fault_tolerance=f, allowed_modes=list(modes), budget=10**6,
                          client_location=near(site()), deadline_at="2026-09-28T12:00:02Z") for i in range(tasks)]
    data["quotes"] = judged([dict(task_id=t["task_id"], agent_id=a["agent_id"], version=1,
                                  compute_cost=rng.randint(5, 50), execution_ms=rng.choice([100, 300, 500]),
                                  expires_at="2026-09-28T12:01:00Z")
                             for t in data["tasks"] for a in data["agents"]], seed, 50)
    data["config"]["agreement_ms"] = {"cft": {str(f): 50}, "bft": {str(f): 100}}
    return data


def as_simulation(planning, values=(1, 2, 3)):
    """Wrap a planning scenario in a simulation envelope that runs `sum-int-v1` on `values`."""
    from bft_mas.workloads import digest

    planning = deepcopy(planning)
    payload = {"values": list(values)}
    for agent in planning["agents"]:
        agent["executors"], agent["result_policies"] = ["sum-int-v1"], ["exact-int-v1"]
    for task in planning["tasks"]:
        task.update(executor="sum-int-v1", result_policy="exact-int-v1", input_ref="artifact:input",
                    input_digest=digest(payload))
    return {"simulation_schema_version": 1, "planning": planning, "inputs": {"artifact:input": payload},
            "simulation": {}}
