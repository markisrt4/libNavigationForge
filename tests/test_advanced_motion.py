"""Regression tests for angular prediction, covariance and flight simulation."""

import math

import pytest

from navigationforge.angular_motion import integrate_orientation
from navigationforge.flight_simulation import advance_turn, simulate_turn
from navigationforge.geospatial import GeoPoint
from navigationforge.kinematics import MotionSample, Provenance, ReferenceFrame, Vector3
from navigationforge.orientation import Quaternion
from navigationforge.reference_frames import transform_vector
from navigationforge.tracking import ObjectTrack
from navigationforge.uncertainty import Covariance3, propagate_position
from navigationforge.wind import wind_corrected_course


def test_angular_motion() -> None:
    q = integrate_orientation(Quaternion(1, 0, 0, 0), Vector3(0, 0, math.pi / 2), 1)
    assert q.rotate(1, 0, 0) == pytest.approx((0, 1, 0), abs=1e-12)


def test_body_roundtrip() -> None:
    q = Quaternion.from_euler(0.1, 0.2, 0.3)
    v = Vector3(1, 2, 3)
    origin = GeoPoint(0.4, 0.5)
    result = transform_vector(v, ReferenceFrame.BODY, ReferenceFrame.ECEF, origin, orientation=q)
    back = transform_vector(result, ReferenceFrame.ECEF, ReferenceFrame.BODY, origin, orientation=q)
    assert (back.x, back.y, back.z) == pytest.approx((1, 2, 3))


def test_covariance() -> None:
    c = Covariance3(1, 4, 9)
    rotated = c.rotate(Quaternion.from_euler(0, 0, math.pi / 2))
    assert (rotated.xx, rotated.yy, rotated.zz) == pytest.approx((4, 1, 9))
    assert propagate_position(c, c, 2) == Covariance3(5, 20, 45)
    with pytest.raises(ValueError):
        Covariance3(1, 1, 1, 2)


def test_flight_turn() -> None:
    samples = simulate_turn(
        GeoPoint(0, 0, 100),
        object_id="a",
        start_s=0,
        course_rad=0,
        speed_m_s=100,
        climb_m_s=2,
        turn_rad_s=0.1,
        interval_s=1,
        count=3,
    )
    assert samples[-1].position.altitude_m == 104
    q = samples[-1].orientation
    assert q is not None
    assert q.to_euler()[2] == pytest.approx(0.2)


def test_wind() -> None:
    result = wind_corrected_course(0, 100, 0, 60)
    assert result is not None
    assert result.ground_speed_m_s == pytest.approx(80)
    assert math.sin(result.heading_rad) == pytest.approx(-0.6)
    assert wind_corrected_course(0, 100, 0, 101) is None


def test_predicted_attitude() -> None:
    track = ObjectTrack()
    track.update(
        MotionSample(
            "a",
            "b",
            0,
            GeoPoint(0, 0),
            Vector3(1, 0, 0),
            orientation=Quaternion(1, 0, 0, 0),
            orientation_provenance=Provenance.MEASURED,
            angular_velocity_rad_s=Vector3(0, 0, 1),
        )
    )
    estimate = track.estimate(1)
    assert estimate is not None and estimate.sample.orientation is not None
    assert estimate.sample.orientation.to_euler()[2] == pytest.approx(1)
    assert estimate.sample.orientation_provenance == Provenance.PREDICTED


def test_interactive_turn_matches_prescribed_track() -> None:
    origin = GeoPoint(0.4, 0.5, 300.0)
    motion = dict(course_rad=0.2, speed_m_s=55.0, climb_m_s=4.0, turn_rad_s=0.1)
    samples = simulate_turn(origin, object_id="sim", start_s=0, interval_s=0.25, count=2, **motion)
    assert advance_turn(origin, elapsed_s=0, **motion) is origin
    assert advance_turn(origin, elapsed_s=0.25, **motion) == samples[1].position
    with pytest.raises(ValueError):
        advance_turn(origin, elapsed_s=-1, **motion)
