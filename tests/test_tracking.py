"""Generic tracking and reference-frame regression tests."""

import math

import pytest

from navigationforge.geospatial import AltitudeReference, GeoPoint, distance_m
from navigationforge.kinematics import MotionSample, Vector3
from navigationforge.reference_frames import (
    ecef_vector_to_enu,
    enu_vector_to_ecef,
    geodetic_to_ecef,
)
from navigationforge.simulation import constant_course
from navigationforge.tracking import ObjectTrack, ObjectTracker
from navigationforge.waypoints import direct_to


def test_prediction_and_staleness() -> None:
    track = ObjectTrack()
    sample = MotionSample("boat", "gps", 100, GeoPoint(0, 0, 10), Vector3(0, 100, -2))
    assert track.update(sample)
    assert not track.update(sample)
    estimate = track.estimate(105)
    assert estimate is not None and estimate.predicted
    assert estimate.sample.timestamp_s == 103
    assert distance_m(sample.position, estimate.sample.position) == pytest.approx(300)
    assert estimate.sample.position.altitude_m == 16
    stale = track.estimate(111)
    assert stale is not None and stale.stale and not stale.predicted


def test_track_capacity() -> None:
    tracker = ObjectTracker(max_tracks=1)
    tracker.update(MotionSample("a", "gps", 1, GeoPoint(0, 0)))
    with pytest.raises(OverflowError):
        tracker.update(MotionSample("b", "gps", 1, GeoPoint(0, 0)))
    tracker.remove("gps", "a")
    assert tracker.estimates(2) == ()


def test_ecef_equator() -> None:
    point = GeoPoint(0, 0, 0, AltitudeReference.ELLIPSOID)
    assert geodetic_to_ecef(point) == Vector3(6378137, 0, 0)
    with pytest.raises(ValueError):
        geodetic_to_ecef(GeoPoint(0, 0, 0))


def test_frame_roundtrip() -> None:
    origin = GeoPoint(0.7, -1.3)
    vector = Vector3(1, 2, 3)
    result = enu_vector_to_ecef(ecef_vector_to_enu(vector, origin), origin)
    assert (result.x, result.y, result.z) == pytest.approx((1, 2, 3))


def test_simulation_and_waypoint() -> None:
    origin = GeoPoint(0, 0, 100)
    samples = constant_course(
        origin,
        object_id="aircraft",
        start_s=100,
        course_rad=math.pi / 2,
        speed_m_s=100,
        climb_m_s=2,
        interval_s=1,
        count=3,
    )
    assert len(samples) == 3
    assert samples[-1].position.altitude_m == 104
    result = direct_to(origin, samples[-1].position)
    assert result.distance_m == pytest.approx(200)
    assert result.course_rad == pytest.approx(math.pi / 2)
    assert direct_to(origin, origin).course_rad is None
