"""Regression coverage for shared synthetic navigation and IMU samples."""

import math
from datetime import datetime, timedelta, timezone

import pytest

from navigationforge.simulated_navigation import (
    advance_demo_state,
    initial_demo_state,
    simulated_imu,
)


def test_demo_and_simulated_sensor_share_motion_and_units() -> None:
    start = datetime(2026, 12, 1, tzinfo=timezone.utc)
    timestamp = start + timedelta(seconds=1)
    sample = advance_demo_state(initial_demo_state(start), 0.08, timestamp)
    acceleration, angular_velocity = simulated_imu("driving", 0.08)
    assert sample.heading_rad == pytest.approx(math.radians(1.5))
    assert sample.acceleration_mps2 == acceleration
    assert sample.angular_velocity_rad_s == angular_velocity
    assert sample.position is not None and sample.position.received_at == timestamp
    assert sample.ground_motion is not None and sample.ground_motion.received_at == timestamp
    assert sample.ground_motion.course_rad == sample.heading_rad
