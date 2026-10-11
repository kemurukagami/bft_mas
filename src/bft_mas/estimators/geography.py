"""Assign locations to regions: the nearest region center by WGS84 surface distance."""

from math import asin, cos, floor, radians, sin, sqrt

from geographiclib.geodesic import Geodesic

from bft_mas.domain import Location, Region

EARTH_RADIUS_M = 6_371_008.8
# A sphere misstates WGS84 distances by well under 1%. Centers within this margin of the
# closest spherical distance are compared exactly; the rest cannot be the nearest.
SPHERE_MARGIN, SPHERE_SLACK_M = 1.02, 10.0


def distance_meters(a: Location, b: Location) -> int:
    """Geodesic distance rounded to the nearest meter (half up), so comparisons are on integers."""
    result = Geodesic.WGS84.Inverse(a.latitude, a.longitude, b.latitude, b.longitude)
    return floor(result["s12"] + 0.5)


def haversine_meters(a: Location, b: Location) -> float:
    """Great-circle distance on a sphere of the Earth's mean radius."""
    lat_a, lat_b = radians(a.latitude), radians(b.latitude)
    h = (sin((lat_b - lat_a) / 2) ** 2
         + cos(lat_a) * cos(lat_b) * sin(radians(b.longitude - a.longitude) / 2) ** 2)
    return 2 * EARTH_RADIUS_M * asin(min(1.0, sqrt(h)))


def nearest_region(location: Location, regions: tuple[Region, ...]) -> str:
    """Name of the region whose center is nearest; equal distances go to the smallest name.

    The result is that of comparing exact WGS84 distances to every center. The spherical
    distance only decides which centers are close enough to need the exact computation.
    """
    rough = [(haversine_meters(location, region.location), region) for region in regions]
    limit = min(d for d, _ in rough) * SPHERE_MARGIN + SPHERE_SLACK_M
    close = [region for d, region in rough if d <= limit]
    if len(close) == 1:
        return close[0].name
    return min(close, key=lambda region: (distance_meters(location, region.location), region.name)).name
