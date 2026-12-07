"""Regression tests for provider-independent route geometry."""

import math

import pytest

from navigationforge.geospatial import GeoPoint
from navigationforge.route_geometry import RouteGeometry


def test_antimeridian_path() -> None:
    start = GeoPoint(0, math.radians(179))
    end = GeoPoint(0, math.radians(-179))
    route = RouteGeometry((start, start, end), 120)
    point, course = route.position_at(route.length_m / 2)
    assert abs(point.longitude_rad) == pytest.approx(math.pi)
    assert course == pytest.approx(math.pi / 2)
    assert route.position_at(route.length_m + 1)[0] == end


def test_zero_length() -> None:
    with pytest.raises(ValueError):
        RouteGeometry((GeoPoint(0, 0), GeoPoint(0, 0)), 10)
