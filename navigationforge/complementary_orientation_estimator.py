# SPDX-FileCopyrightText: 2026 Mark G. Russell
# SPDX-License-Identifier: MIT

"""! @brief Complementary-filter orientation estimation for a six-axis IMU."""

from __future__ import annotations

import math

from navigationforge.kinematics import Vector3
from navigationforge.orientation_estimator_if import (
    Orientation,
    OrientationEstimatorIf,
)


class ComplementaryOrientationEstimator(OrientationEstimatorIf):
    """! @brief Estimate relative orientation from acceleration and angular velocity."""

    def __init__(self, filter_time_constant_s: float = 0.5) -> None:
        """! @brief Initialize the relative attitude filter.

        @param self Estimator instance.
        @param filter_time_constant_s Nonnegative filter time constant in seconds.
        """
        if filter_time_constant_s < 0.0:
            raise ValueError("filter_time_constant_s must not be negative")

        self._filter_time_constant_s = filter_time_constant_s
        self._started = False
        self._heading_rad = 0.0
        self._pitch_rad = 0.0
        self._roll_rad = 0.0

    def start(self, acceleration_mps2: Vector3) -> None:
        """! @brief Initialize tilt from measured acceleration and zero relative heading.

        @param self Estimator instance.
        @param acceleration_mps2 Body-axis acceleration in meters per second squared.
        """
        self._pitch_rad, self._roll_rad = self._tilt_from_acceleration(acceleration_mps2)
        self._heading_rad = 0.0
        self._started = True

    def stop(self) -> None:
        """! @brief Mark the estimator stopped.

        @param self Estimator instance.
        """
        self._started = False

    def update(
        self,
        acceleration_mps2: Vector3,
        angular_velocity_rad_s: Vector3,
        elapsed_s: float,
    ) -> Orientation:
        """! @brief Integrate gyroscope measurements and correct tilt from acceleration.

        @param self Running estimator.
        @param acceleration_mps2 Body-axis acceleration in meters per second squared.
        @param angular_velocity_rad_s Body-axis angular rates in radians per second.
        @param elapsed_s Integration interval in seconds.
        @return Relative heading, pitch and roll in radians.
        """
        if not self._started:
            raise RuntimeError("orientation estimator has not been started")

        acceleration_pitch_rad, acceleration_roll_rad = self._tilt_from_acceleration(
            acceleration_mps2
        )
        gyro_roll_rad = self._normalize_signed_angle(
            self._roll_rad + (angular_velocity_rad_s.x * elapsed_s)
        )
        gyro_pitch_rad = self._pitch_rad + (angular_velocity_rad_s.y * elapsed_s)
        filter_weight = self._filter_weight(elapsed_s)

        # Roll is circular. Correct toward the accelerometer using the shortest
        # signed angular distance so values near +pi/-pi remain neighbors.
        roll_error_rad = self._normalize_signed_angle(acceleration_roll_rad - gyro_roll_rad)
        self._roll_rad = self._normalize_signed_angle(
            gyro_roll_rad + (1.0 - filter_weight) * roll_error_rad
        )
        blended_pitch_rad = (
            filter_weight * gyro_pitch_rad + (1.0 - filter_weight) * acceleration_pitch_rad
        )
        self._pitch_rad = max(-(math.pi / 2), min((math.pi / 2), blended_pitch_rad))
        self._heading_rad = (self._heading_rad + (angular_velocity_rad_s.z * elapsed_s)) % math.tau

        return Orientation(
            heading_rad=self._heading_rad,
            pitch_rad=self._pitch_rad,
            roll_rad=self._roll_rad,
        )

    def reset_heading(self, heading_rad: float = 0.0) -> None:
        """! @brief Set the relative heading reference.

        @param self Estimator instance.
        @param heading_rad Finite relative heading in radians.
        """
        if not math.isfinite(heading_rad):
            raise ValueError("heading_rad must be finite")

        self._heading_rad = heading_rad % math.tau

    def _filter_weight(self, elapsed_s: float) -> float:
        if elapsed_s <= 0.0:
            return 1.0

        return self._filter_time_constant_s / (self._filter_time_constant_s + elapsed_s)

    @staticmethod
    def _normalize_signed_angle(angle_rad: float) -> float:
        """! @brief Normalize an angle to the telemetry roll domain [-pi, pi]."""
        normalized = (angle_rad + math.pi) % math.tau - math.pi
        if normalized == -math.pi and angle_rad > 0.0:
            return math.pi
        return normalized

    @staticmethod
    def _tilt_from_acceleration(
        acceleration: Vector3,
    ) -> tuple[float, float]:
        pitch_rad = math.atan2(-acceleration.x, math.hypot(acceleration.y, acceleration.z))
        roll_rad = math.atan2(acceleration.y, acceleration.z)
        return pitch_rad, roll_rad
