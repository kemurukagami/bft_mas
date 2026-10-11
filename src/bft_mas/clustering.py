"""Regions from locations by clustering (DECISIONS DEC-41).

Complete-linkage clustering of the agents' distinct locations, measured with haversine
(great-circle) distances and stopped at a width limit: the two groups whose farthest members are closest
are merged, as long as the merged group is no wider than the limit. Each group becomes a
region whose center is its most central location.

The link table is computed from distances too. A link's distance is that of the two
farthest-apart agent locations it serves, so it is never less than the distance between
any two of them. Its latency is that distance at a rate, rounded up, so it is never understated; its
price is a base plus one step per full unit of distance. Both keep the triangle inequality
the scenario parser requires.

This module and candidates/bounded.py are the only ones importing numpy.
"""

from dataclasses import dataclass
from fractions import Fraction
from math import ceil, floor

from bft_mas.estimators.geography import EARTH_RADIUS_M

MAX_SITES = 8_000            # the distance matrix has one entry per pair of distinct agent locations


@dataclass(frozen=True)
class Settings:
    max_width_km: Fraction                           # no two locations of a cluster are farther apart
    latency_base_ms: int = 2
    latency_ms_per_100km: Fraction = Fraction(1)
    price_base: int = 1
    price_per_1000km: Fraction = Fraction(1)
    max_regions: int = 100


def haversine_matrix(sites, others=None):
    """Great-circle distances in meters between (latitude, longitude) points: all pairs of
    `sites`, or one row per point of `others` against the sites."""
    import numpy as np

    def radians(points):
        return (np.radians(np.array([p[0] for p in points], dtype=np.float64)),
                np.radians(np.array([p[1] for p in points], dtype=np.float64)))

    lat, lon = radians(sites)
    row_lat, row_lon = (lat, lon) if others is None else radians(others)
    out = np.empty((len(row_lat), len(sites)), dtype=np.float64)
    for start in range(0, len(row_lat), 512):        # in blocks of rows, to bound the temporaries
        rows = slice(start, start + 512)
        h = (np.sin((lat[None, :] - row_lat[rows, None]) / 2) ** 2
             + np.cos(row_lat[rows, None]) * np.cos(lat[None, :]) * np.sin((lon[None, :] - row_lon[rows, None]) / 2) ** 2)
        out[rows] = 2 * EARTH_RADIUS_M * np.arcsin(np.sqrt(np.minimum(1.0, h)))
    if others is None:
        np.fill_diagonal(out, 0.0)
    return out


def complete_linkage(distance, limit):
    """Groups of indices from complete-linkage clustering stopped at `limit`: every group is
    at most `limit` wide, and no two groups could be merged within the limit.

    Nearest-neighbor chain on a full distance matrix. Distances above the limit are treated
    as infinite, which changes no merge within the limit (a group's distance to a merged
    group is the larger of its distances to the parts) and ends the search early."""
    import numpy as np

    n = len(distance)
    d = np.where(distance <= limit, distance, np.inf)
    np.fill_diagonal(d, np.inf)
    parent = list(range(n))
    open_ = np.ones(n, dtype=bool)                   # groups that may still merge
    chain = []
    while True:
        if not chain:
            if not open_.any():
                break
            chain.append(int(np.argmax(open_)))
        a = chain[-1]
        b = int(np.argmin(d[a]))
        if len(chain) > 1 and d[a, chain[-2]] <= d[a, b]:
            b = chain[-2]                            # on a tie keep the previous link, so the chain ends
        if d[a, b] == np.inf:                        # nothing within the limit: final (only at a chain's start)
            open_[a] = False
            chain.pop()
        elif len(chain) > 1 and b == chain[-2]:      # mutual nearest neighbors: merge
            chain.pop()
            chain.pop()
            keep, drop = min(a, b), max(a, b)
            merged = np.maximum(d[keep], d[drop])
            d[keep, :] = merged
            d[:, keep] = merged
            d[keep, keep] = np.inf
            d[drop, :] = np.inf
            d[:, drop] = np.inf
            open_[drop] = False
            parent[drop] = keep
        else:
            chain.append(b)

    def root(i):
        while parent[i] != i:
            i = parent[i]
        return i

    groups = {}
    for i in range(n):
        groups.setdefault(root(i), []).append(i)
    return sorted(groups.values())


def central(distance, group):
    """The member of the group whose farthest other member is nearest (lowest index on a tie)."""
    import numpy as np

    members = np.array(group)
    return int(members[np.argmin(distance[np.ix_(members, members)].max(axis=1))])


def cluster(sites, limit_m):
    """Sorted distinct sites -> (distance matrix, groups of site indices, center index per group)."""
    distance = haversine_matrix(sites)
    groups = complete_linkage(distance, limit_m)
    return distance, groups, [central(distance, group) for group in groups]


def link_values(distance, members, settings: Settings):
    """{(a, b): (message_price, latency_ms)} for regions a <= b, given each region's member indices.

    A link's distance is that of the two farthest-apart locations it serves, rounded up to whole
    meters, plus 1 m between different regions: never less than the distance between any two of
    its locations. These integer distances satisfy the triangle inequality, because the
    great-circle distance does and the extra meter absorbs floating-point error. So do the
    values: base + ceil(rate x distance) is non-decreasing and subadditive, and
    base + floor(rate x distance) is too when the base is at least 1 or the rate is 0
    (floor(x + y) <= floor(x) + floor(y) + 1), which `region_settings` enforces."""
    import numpy as np

    values = {}
    for a in range(len(members)):
        for b in range(a, len(members)):
            meters = ceil(float(distance[np.ix_(members[a], members[b])].max())) + (a != b)
            values[a, b] = (settings.price_base + floor(settings.price_per_1000km * meters / 1_000_000),
                            settings.latency_base_ms + ceil(settings.latency_ms_per_100km * meters / 100_000))
    return values
