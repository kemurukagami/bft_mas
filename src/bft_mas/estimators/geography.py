"""WGS84 surface distance, rounded to the nearest meter (half up)."""

from itertools import combinations
from math import floor

from geographiclib.geodesic import Geodesic

from bft_mas.domain import AgentSpec, Distance, Location


def distance_meters(a: Location, b: Location) -> int:
    result = Geodesic.WGS84.Inverse(a.latitude, a.longitude, b.latitude, b.longitude)
    return floor(result["s12"] + 0.5)


def pairwise_distances(agents: tuple[AgentSpec, ...]) -> tuple[Distance, ...]:
    ordered = sorted(agents, key=lambda agent: agent.agent_id)
    return tuple(Distance(a.agent_id, b.agent_id, distance_meters(a.location, b.location))
                 for a, b in combinations(ordered, 2))
