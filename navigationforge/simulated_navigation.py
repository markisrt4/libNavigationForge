# SPDX-FileCopyrightText: 2026 Mark G. Russell
# SPDX-License-Identifier: MIT

"""! @brief Deterministic IMU and navigation samples for hardware-independent demos."""

import math
from dataclasses import replace
from datetime import datetime

from navigationforge.kinematics import Vector3
from navigationforge.navigation_state import GroundMotionState, NavigationState, PositionState

_GRAVITY_MPS2 = 9.80665
_ZERO = Vector3(0, 0, 0)
_REFERENCE_LATITUDE_RAD = math.radians(42.3314)
_REFERENCE_LONGITUDE_RAD = math.radians(-83.0458)
_POSITION_AMPLITUDE_RAD = math.radians(0.002)


def _driving_motion(phase_rad: float) -> tuple[Vector3, Vector3]:
    return (
        Vector3(
            1.2 * math.sin(phase_rad * 1.3),
            0.8 * math.cos(phase_rad),
            0.15 * math.sin(phase_rad * 0.5),
        ),
        Vector3(0.01, 0.02, 0.04),
    )


def simulated_imu(profile: str, phase_rad: float) -> tuple[Vector3, Vector3]:
    """! @brief Return acceleration including gravity and body angular velocity.

    @param profile Motion pattern, either driving or stationary.
    @param phase_rad Driving waveform phase in radians.
    @return Acceleration including gravity in meters per second squared and body angular velocity in
        radians per second.
    """
    if profile == "stationary":
        return Vector3(0, 0, _GRAVITY_MPS2), _ZERO
    if profile != "driving":
        raise ValueError(f"unsupported simulated IMU profile: {profile}")
    linear, angular = _driving_motion(phase_rad)
    return Vector3(linear.x, linear.y, linear.z + _GRAVITY_MPS2), angular


def initial_demo_state(timestamp: datetime) -> NavigationState:
    """! @brief Start the vehicle demonstration at a reproducible geographic fix.

    @param timestamp Time assigned to the initial sample and its component reports.
    @return Initial navigation state with a fixed geographic position and zero ground speed.
    """
    return NavigationState(
        timestamp=timestamp,
        heading_rad=0,
        pitch_rad=0,
        roll_rad=0,
        acceleration_mps2=Vector3(0, 0, _GRAVITY_MPS2),
        linear_acceleration_mps2=_ZERO,
        angular_velocity_rad_s=_ZERO,
        position=PositionState(
            received_at=timestamp,
            latitude_rad=_REFERENCE_LATITUDE_RAD,
            longitude_rad=_REFERENCE_LONGITUDE_RAD,
            altitude_m=180,
            fix_mode=3,
            satellites_visible=12,
            satellites_used=9,
            accuracy_m=3,
            source="simulation",
        ),
        ground_motion=GroundMotionState(
            received_at=timestamp,
            speed_mps=0,
            course_rad=0,
            source="simulation",
        ),
    )


def advance_demo_state(
    previous: NavigationState, phase_rad: float, timestamp: datetime
) -> NavigationState:
    """! @brief Update the demonstration while respecting the caller's heading reset.

    @param previous Navigation state with position and ground motion present, using the caller's
        heading as the starting value.
    @param phase_rad Driving waveform phase in radians.
    @param timestamp Time assigned to the new sample and its component reports.
    @return Updated navigation state with synthetic motion, attitude and position.
    """
    if previous.position is None or previous.ground_motion is None:
        raise ValueError("Simulation requires a position and ground-motion state")
    heading_rad = (previous.heading_rad + math.radians(1.5)) % math.tau
    linear, angular = _driving_motion(phase_rad)
    position = replace(
        previous.position,
        received_at=timestamp,
        latitude_rad=_REFERENCE_LATITUDE_RAD + _POSITION_AMPLITUDE_RAD * math.sin(phase_rad * 0.1),
        longitude_rad=_REFERENCE_LONGITUDE_RAD
        + _POSITION_AMPLITUDE_RAD * math.cos(phase_rad * 0.1),
        altitude_m=180 + 8 * math.sin(phase_rad * 0.2),
    )
    ground_motion = replace(
        previous.ground_motion,
        received_at=timestamp,
        speed_mps=8 + 3 * math.sin(phase_rad * 0.4),
        course_rad=heading_rad,
    )
    return replace(
        previous,
        timestamp=timestamp,
        heading_rad=heading_rad,
        pitch_rad=math.radians(12) * math.sin(phase_rad * 0.7),
        roll_rad=math.radians(18) * math.sin(phase_rad),
        acceleration_mps2=Vector3(linear.x, linear.y, linear.z + _GRAVITY_MPS2),
        linear_acceleration_mps2=linear,
        angular_velocity_rad_s=angular,
        position=position,
        ground_motion=ground_motion,
    )
