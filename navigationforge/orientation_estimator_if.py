# SPDX-FileCopyrightText: 2026 Mark G. Russell
# SPDX-License-Identifier: MIT

"""! @brief Interfaces and values used by navigation orientation estimators."""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from navigationforge.kinematics import Vector3


@dataclass(frozen=True, slots=True)
class Orientation:
    """! @brief Represent heading, pitch, and roll in radians."""

    heading_rad: float
    pitch_rad: float
    roll_rad: float


class OrientationEstimatorIf(ABC):
    """! @brief Convert sensor measurements into an orientation estimate."""

    @abstractmethod
    def start(self, acceleration_mps2: Vector3) -> None:
        """! @brief Initialize the estimator from the first sensor sample.

        @param self Orientation estimator instance.
        @param acceleration_mps2 Initial x/y/z acceleration vector in m/s².
        """

    @abstractmethod
    def stop(self) -> None:
        """! @brief Release resources owned by the estimator.

        @param self Orientation estimator instance.
        """

    @abstractmethod
    def update(
        self,
        acceleration_mps2: Vector3,
        angular_velocity_rad_s: Vector3,
        elapsed_s: float,
    ) -> Orientation:
        """! @brief Update the orientation estimate.

        @param self Orientation estimator instance.
        @param acceleration_mps2 Current x/y/z acceleration vector in m/s².
        @param angular_velocity_rad_s Current x/y/z angular velocity in rad/s.
        @param elapsed_s Seconds elapsed since the previous update.
        @return Heading, pitch, and roll in radians.
        """

    @abstractmethod
    def reset_heading(self, heading_rad: float = 0.0) -> None:
        """! @brief Set the estimator's heading reference.

        @param self Orientation estimator instance.
        @param heading_rad New heading reference in radians.
        """
