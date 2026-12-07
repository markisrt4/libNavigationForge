"""Hardware-free tests for extracted navigation processing."""

import math
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from navigationforge.gnss import has_usable_position, normalize_report
from navigationforge.inertial import (
    InertialEstimator,
    InertialSample,
    calibrate_stationary,
    correct_motion,
    remove_gravity,
)
from navigationforge.kinematics import Vector3
from navigationforge.legacy_adapter import horizontal_velocity, position_to_motion
from navigationforge.navigation_state import PositionState


def test_stationary_calibration() -> None:
    sample = InertialSample(Vector3(0, 0, 10), Vector3(0.1, 0.2, 0.3))
    calibration = calibrate_stationary([sample] * 10)
    corrected = correct_motion(sample, calibration)
    assert corrected.acceleration_mps2.z == pytest.approx(9.80665)
    assert corrected.angular_velocity_rad_s.z == pytest.approx(0)
    assert calibration.sample_count == 10


def test_calibration_rejects_no_gravity() -> None:
    with pytest.raises(RuntimeError, match="no gravity"):
        calibrate_stationary([InertialSample(Vector3(0, 0, 0), Vector3(0, 0, 0))])


def test_gravity_removal() -> None:
    assert remove_gravity(Vector3(-9.80665, 0, 0), math.pi / 2, 0).z == pytest.approx(0, abs=1e-12)


def test_inertial_estimation() -> None:
    estimator = InertialEstimator()
    sample = InertialSample(Vector3(0, 0, 9.80665), Vector3(0, 0, math.pi / 2))
    estimator.start(sample)
    state = estimator.update(sample, 1, datetime.now(timezone.utc))
    assert state.heading_rad == pytest.approx(math.pi / 2)
    assert state.linear_acceleration_mps2 == Vector3(0, 0, 0)
    estimator.stop()


def test_gnss_conversion() -> None:
    report = SimpleNamespace(
        latitude=42.0,
        longitude=-83.0,
        altitude=100.0,
        speed=10.0,
        track=90.0,
        mode=3,
        satellites_visible=12,
        satellites_used=9,
    )
    state = normalize_report(report, source="gpsd", received_at=datetime.now(timezone.utc))
    assert has_usable_position(state)
    assert state.course_rad == pytest.approx(math.pi / 2)
    motion = position_to_motion(state, object_id="vehicle")
    assert motion is not None
    assert motion.position.latitude_rad == pytest.approx(math.radians(42))
    assert motion.velocity_m_s is None
    assert horizontal_velocity(10, math.pi / 2) == pytest.approx((0, 10))


@pytest.mark.parametrize("latitude", [None, math.radians(91), float("nan")])
def test_invalid_position(latitude: float | None) -> None:
    state = PositionState(latitude_rad=latitude, longitude_rad=0, fix_mode=3)
    assert position_to_motion(state, object_id="vehicle") is None
