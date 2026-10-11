"""Derive a scenario's regions and link table from its parties' locations (`bft-mas regions`;
DECISIONS DEC-41).

Only the agents define regions (DEC-42). Their distinct locations are clustered (complete
linkage, haversine distances, a width limit); each cluster's most central location becomes a
region center, and each link is priced by the two farthest-apart agents it serves, so no link
understates a distance between agents. Every party, including each client and the
orchestrator, is then assigned to its nearest center by the planner's own rule, so the planner
needs no change. A client far from every agent takes its nearest region's values, which can
understate its distance; the report says by how much. The
input's `network.regions` and `network.links` are ignored and replaced; the result is
re-validated by the scenario or envelope parser before it is returned.
"""

from fractions import Fraction
from math import ceil

from bft_mas.clustering import MAX_SITES, Settings, cluster, haversine_matrix, link_values
from bft_mas.domain import InputError, Location, Region
from bft_mas.estimators.geography import nearest_region
from bft_mas.interfaces.scenario import array, integer, location, parse_scenario, record
from bft_mas.interfaces.simulation import number, parse_simulation


def region_settings(max_width_km, latency_base_ms=2, latency_ms_per_100km=1, price_base=1, price_per_1000km=1,
                    max_regions=100) -> Settings:
    """Checked settings. The link rates are assumptions, not measurements; the defaults give the
    example network's 2 ms and 1 credit within a region and about 1 ms per 100 km beyond."""
    at = "regions."
    settings = Settings(
        Fraction(str(number(max_width_km, at + "max_width_km", positive=True))),
        integer(latency_base_ms, at + "latency_base_ms"),
        Fraction(str(number(latency_ms_per_100km, at + "latency_ms_per_100km"))),
        integer(price_base, at + "price_base"),
        Fraction(str(number(price_per_1000km, at + "price_per_1000km"))),
        integer(max_regions, at + "max_regions", 1),
    )
    if settings.price_base == 0 and settings.price_per_1000km:
        # Prices step down to whole credits, which keeps the triangle inequality only with a base of 1 or more.
        raise InputError(at + "price_base", "must be at least 1 when the price grows with distance")
    return settings


def _parties(planning, prefix):
    """(kind, latitude, longitude) of every party, read with the scenario parser's location rules."""
    record(planning, prefix.rstrip(".") or "$", ("network", "agents", "tasks"),
           ("schema_version", "planning_time", "skills", "quotes", "config"))
    network = record(planning["network"], prefix + "network", ("orchestrator_location",), ("regions", "links"))
    where = location(network["orchestrator_location"], prefix + "network.orchestrator_location")
    parties = [("orchestrator", where.latitude, where.longitude)]
    for kind, field, key in (("agent", "agents", "location"), ("client", "tasks", "client_location")):
        for i, raw in enumerate(array(planning[field], prefix + field)):
            at = f"{prefix}{field}[{i}]"
            if not isinstance(raw, dict) or key not in raw:
                raise InputError(at, f"missing fields: {key}")
            where = location(raw[key], f"{at}.{key}")
            parties.append((kind, where.latitude, where.longitude))
    return parties


def apply_regions(document, settings: Settings) -> tuple[dict, dict]:
    """The document with its `network` regions and links derived from the parties' locations,
    and a report of the regions. The input is not modified; the result shares its unchanged
    sections (agents, tasks, quotes, ...) with it."""
    import numpy as np          # only for indexing the distance matrix that the clustering returns

    envelope = isinstance(document, dict) and "simulation_schema_version" in document
    if envelope:
        record(document, "$", ("simulation_schema_version", "planning", "inputs", "simulation"))
    planning = document["planning"] if envelope else document
    prefix = "planning." if envelope else ""
    parties = _parties(planning, prefix)
    sites = sorted({(lat, lon) for kind, lat, lon in parties if kind == "agent"})      # only agents define regions
    if not sites:
        raise InputError(prefix + "agents", "at least one agent is needed to derive regions")
    if len(sites) > MAX_SITES:
        raise InputError("regions", f"{len(sites)} distinct agent locations; at most {MAX_SITES} are supported")

    distance, groups, centers = cluster(sites, float(settings.max_width_km * 1000))
    if len(groups) > settings.max_regions:
        raise InputError("regions.max_regions", f"{len(groups)} regions exceed the limit of {settings.max_regions}; "
                                                "raise the width limit or the region limit")
    # Regions are named from west to east. Each agent location then goes to its nearest center by
    # the planner's rule (exact WGS84, ties to the smallest name), which may differ from its cluster.
    order = sorted(range(len(groups)), key=lambda g: (sites[centers[g]][1], sites[centers[g]][0]))
    digits = max(2, len(str(len(groups))))
    names = [f"r{rank + 1:0{digits}d}" for rank in range(len(groups))]
    centers = [centers[g] for g in order]
    regions = tuple(Region(name, Location(*sites[c])) for name, c in zip(names, centers))
    clustered = {site: rank for rank, g in enumerate(order) for site in groups[g]}
    index = {name: rank for rank, name in enumerate(names)}
    assigned = [index[nearest_region(Location(*site), regions)] for site in sites]
    members = [[s for s, rank in enumerate(assigned) if rank == r] for r in range(len(names))]
    values = link_values(distance, members, settings)
    # Clients and the orchestrator define no region: each is mapped to its nearest center.
    others = sorted({(lat, lon) for kind, lat, lon in parties if kind != "agent"})
    mapped = [index[nearest_region(Location(*where), regions)] for where in others]

    # Only `network` changes, so the other sections are shared with the input rather than copied:
    # copying a large batch's quotes would cost more than the clustering.
    result = dict(document)
    if envelope:
        result["planning"] = dict(planning)
    target = result["planning"] if envelope else result
    target["network"] = {
        "regions": [{"name": name, "location": {"latitude": sites[c][0], "longitude": sites[c][1]}}
                    for name, c in zip(names, centers)],
        "orchestrator_location": dict(planning["network"]["orchestrator_location"]),
        "links": [{"between": [names[a], names[b]], "message_price": price, "latency_ms": latency}
                  for (a, b), (price, latency) in sorted(values.items())],
    }
    snapshot = parse_simulation(result).planning if envelope else parse_scenario(result)      # must be valid input
    place = {where: rank for rank, where in zip(mapped + assigned, others + sites)}
    derived = ([(a.location, a.region) for a in snapshot.agents] + [(t.client_location, t.client_region) for t in snapshot.tasks]
               + [(snapshot.network.orchestrator_location, snapshot.network.orchestrator_region)])
    if any(names[place[where.latitude, where.longitude]] != region for where, region in derived):
        raise RuntimeError("region assignment differs from the planner's")

    count = {kind: [0] * len(names) for kind in ("agent", "client", "orchestrator")}
    for kind, lat, lon in parties:
        count[kind][place[lat, lon]] += 1
    radius = [float(distance[c, m].max()) for c, m in zip(centers, members)]
    width = [float(distance[np.ix_(m, m)].max()) for m in members]
    # A link's overestimate: its latency minus the distance-based latency of its two closest locations.
    overestimate = 0
    for (a, b), (_, latency) in values.items():
        closest = Fraction(float(distance[np.ix_(members[a], members[b])].min()))
        overestimate = max(overestimate, latency - settings.latency_base_ms
                           - ceil(settings.latency_ms_per_100km * closest / 100_000))
    # Clients and the orchestrator take their region's link values. Their distance to a region's
    # agents can exceed what the link was priced for: the shortfall, on the legs between them and agents.
    cross = haversine_matrix(sites, others)
    away = [float(cross[i, centers[rank]]) for i, rank in enumerate(mapped)]      # distance to the region's center
    orchestrator = parties[0][1:]
    clients = {(lat, lon) for kind, lat, lon in parties if kind == "client"}
    understated = 0
    for i, rank in enumerate(mapped):
        for r in range(len(names)):
            farthest = Fraction(float(cross[i, members[r]].max()))
            needed = settings.latency_base_ms + ceil(settings.latency_ms_per_100km * farthest / 100_000)
            understated = max(understated, needed - values[min(rank, r), max(rank, r)][1])
    report = {
        "regions": len(names), "locations": len(sites),
        "max_width_km": float(settings.max_width_km),
        "link_model": {"latency_base_ms": settings.latency_base_ms,
                       "latency_ms_per_100km": float(settings.latency_ms_per_100km),
                       "price_base": settings.price_base, "price_per_1000km": float(settings.price_per_1000km)},
        "largest_radius_km": round(max(radius) / 1000, 3), "largest_width_km": round(max(width) / 1000, 3),
        "moved_locations": sum(clustered[s] != rank for s, rank in enumerate(assigned)),
        "largest_latency_overestimate_ms": overestimate,
        "farthest_client_km": round(max((d for d, where in zip(away, others) if where in clients), default=0.0) / 1000, 3),
        "orchestrator_km": round(away[others.index(orchestrator)] / 1000, 3),
        "largest_understatement_ms": understated,
        "region_list": [{
            "name": names[r], "center": {"latitude": sites[centers[r]][0], "longitude": sites[centers[r]][1]},
            "locations": len(members[r]), "agents": count["agent"][r], "clients": count["client"][r],
            "orchestrator": bool(count["orchestrator"][r]),
            "radius_km": round(radius[r] / 1000, 3), "width_km": round(width[r] / 1000, 3),
        } for r in range(len(names))],
    }
    return result, report
