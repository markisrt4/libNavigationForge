"""Numerical regression tests for generic motion and aviation geometry."""

import math

import pytest

from navigationforge.flight_plan import FlightPlan
from navigationforge.geospatial import AltitudeReference, GeoPoint, distance_m
from navigationforge.kinematics import MotionSample, Provenance, Vector3
from navigationforge.orientation import Quaternion
from navigationforge.reference_frames import ecef_to_geodetic, geodetic_to_ecef
from navigationforge.tracking import ObjectTrack, ObjectTracker


@pytest.mark.parametrize("lat,lon", [(0, 0), (45, 179), (-89, -120), (90, 0)])
def test_geodetic_roundtrip(lat: float, lon: float) -> None:
    point = GeoPoint(math.radians(lat), math.radians(lon), 1200, AltitudeReference.ELLIPSOID)
    result = ecef_to_geodetic(geodetic_to_ecef(point))
    assert result.latitude_rad == pytest.approx(point.latitude_rad, abs=1e-10)
    assert result.longitude_rad == pytest.approx(point.longitude_rad, abs=1e-10)
    assert result.altitude_m == pytest.approx(1200, abs=1e-6)


def test_rotation() -> None:
    q = Quaternion.from_euler(0, 0, math.pi / 2)
    assert q.rotate(2, 0, 0) == pytest.approx((0, 2, 0))
    assert q.to_euler() == pytest.approx((0, 0, math.pi / 2))
    assert q.conjugate().rotate(*q.rotate(1, 2, 3)) == pytest.approx((1, 2, 3))


def test_interpolation() -> None:
    track = ObjectTrack()
    for time, lon, yaw in [(0, 179, 170), (10, -179, -170)]:
        track.update(
            MotionSample(
                "object",
                "source",
                time,
                GeoPoint(0, math.radians(lon)),
                orientation=Quaternion.from_euler(0, 0, math.radians(yaw)),
                orientation_provenance=Provenance.MEASURED,
            )
        )
    result = track.sample_at(5)
    assert result is not None and result.orientation is not None
    assert abs(result.position.longitude_rad) == pytest.approx(math.pi)
    assert abs(result.orientation.to_euler()[2]) == pytest.approx(math.pi)
    assert result.position_provenance == Provenance.INTERPOLATED
    assert track.sample_at(-1) is None


def test_acceleration_prediction() -> None:
    track = ObjectTrack()
    track.update(MotionSample("a", "b", 0, GeoPoint(0, 0), Vector3(10, 0, 0), Vector3(2, 0, 0)))
    estimate = track.estimate(2)
    assert estimate is not None
    assert distance_m(GeoPoint(0, 0), estimate.sample.position) == pytest.approx(24)
    assert estimate.sample.velocity_m_s == Vector3(14, 0, 0)
    assert estimate.sample.position_provenance == Provenance.PREDICTED


def test_expiration() -> None:
    tracker = ObjectTracker()
    tracker.update(MotionSample("a", "b", 0, GeoPoint(0, 0)))
    assert tracker.expire(61) == 1


def test_leg_progress() -> None:
    plan = FlightPlan((GeoPoint(0, 0), GeoPoint(0, 0.1)))
    progress = plan.progress(0, GeoPoint(0, 0.05), 100)
    assert progress.cross_track_m == pytest.approx(0, abs=1e-8)
    assert progress.along_track_m == pytest.approx(progress.remaining_m)
    assert progress.eta_s == pytest.approx(progress.remaining_m / 100)
