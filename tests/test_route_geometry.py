"""Regression tests for provider-independent route geometry."""

import math

import pytest

from navigationforge.geospatial import AltitudeReference, GeoPoint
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


def test_project_across_antimeridian() -> None:
    start = GeoPoint(0, math.radians(179))
    end = GeoPoint(0, math.radians(-179))
    geometry = RouteGeometry((start, start, end), 120)
    projected = geometry.project(GeoPoint(math.radians(0.25), math.pi))
    assert projected.distance_along_route_m == pytest.approx(geometry.length_m / 2)
    assert projected.distance_from_route_m == pytest.approx(27_798.77, abs=0.01)


def test_project_high_latitude_great_circle() -> None:
    start = GeoPoint(math.radians(80), math.radians(-45))
    end = GeoPoint(math.radians(80), math.radians(45))
    geometry = RouteGeometry((start, end), 120)
    midpoint, _ = geometry.position_at(geometry.length_m / 2)
    assert midpoint.latitude_rad > start.latitude_rad
    projected = geometry.project(midpoint)
    assert projected.distance_along_route_m == pytest.approx(geometry.length_m / 2)
    assert projected.distance_from_route_m == pytest.approx(0, abs=1e-6)
    assert geometry.project(end).distance_along_route_m == pytest.approx(geometry.length_m)


def test_interpolation_keeps_altitude_reference_and_updates_course() -> None:
    start = GeoPoint.from_degrees(80, -45, 500, AltitudeReference.ELLIPSOID)
    end = GeoPoint.from_degrees(80, 45, 1000, AltitudeReference.ELLIPSOID)
    route = RouteGeometry((start, end), 60)
    point, course_rad = route.position_at(route.length_m / 2)
    assert point.altitude_m == pytest.approx(750)
    assert point.altitude_reference is AltitudeReference.ELLIPSOID
    assert course_rad == pytest.approx(math.pi / 2)
    assert route.position_at(route.length_m)[0] == end
