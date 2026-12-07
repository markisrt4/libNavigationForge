"""Route timing remains monotonic with repeated geometry vertices."""

import pytest

from navigationforge.geospatial import GeoPoint
from navigationforge.route_geometry import RouteGeometry
from navigationforge.route_timing import RouteTiming


def test_distance_proportional_timing() -> None:
    start = GeoPoint(0, 0)
    route = RouteGeometry((start, start, GeoPoint(0, 0.01)), 60)
    timing = RouteTiming(route, ())
    assert timing.elapsed_s(0) == 0
    assert timing.elapsed_s(route.length_m / 2) == pytest.approx(30)
    assert timing.remaining_s(route.length_m * 2) == 0
