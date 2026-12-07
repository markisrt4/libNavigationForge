"""Hardware-free navigation foundation tests."""

import math

import pytest

from navigationforge.aviation import estimate_attitude
from navigationforge.geospatial import GeoPoint, destination, distance_m, initial_bearing_rad
from navigationforge.kinematics import MotionSample, Vector3
from navigationforge.orientation import Quaternion


def test_antimeridian() -> None:
    first = GeoPoint(0, math.radians(179))
    second = GeoPoint(0, math.radians(-179))
    assert distance_m(first, second) == pytest.approx(222390, rel=1e-5)
    assert initial_bearing_rad(first, second) == pytest.approx(math.pi / 2)
    assert destination(first, math.pi / 2, distance_m(first, second)).longitude_rad == pytest.approx(
        second.longitude_rad
    )


def test_invalid_coordinates() -> None:
    with pytest.raises(ValueError):
        GeoPoint(math.pi, 0)
    with pytest.raises(ValueError):
        GeoPoint(0, math.nan)


def test_quaternion_normalization() -> None:
    assert Quaternion(2, 0, 0, 0) == Quaternion(1, 0, 0, 0)
    with pytest.raises(ValueError):
        Quaternion(0, 0, 0, 0)


def test_level_flight() -> None:
    assert estimate_attitude(100, 0, 0, 0) == Quaternion(1, 0, 0, 0)


def test_invalid_speed() -> None:
    with pytest.raises(ValueError):
        estimate_attitude(0, 0, 0, 0)


def test_generic_motion() -> None:
    sample = MotionSample("robot", "simulation", 1.0, GeoPoint(0, 0), Vector3(1, 0, 0))
    assert sample.orientation is None
