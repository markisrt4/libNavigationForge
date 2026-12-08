"""! @brief Hardware-independent stationary calibration and inertial estimation."""

import math
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from navigationforge.complementary_orientation_estimator import ComplementaryOrientationEstimator
from navigationforge.kinematics import Vector3
from navigationforge.motion_calibration import MotionCalibration
from navigationforge.navigation_state import GroundMotionState, NavigationState, PositionState
from navigationforge.orientation_estimator_if import OrientationEstimatorIf

STANDARD_GRAVITY_MPS2 = 9.80665


@dataclass(frozen=True, slots=True)
class InertialSample:
    """! @brief Body-axis accelerometer and gyroscope measurements in SI units."""

    acceleration_mps2: Vector3
    angular_velocity_rad_s: Vector3


def subtract(left: Vector3, right: Vector3) -> Vector3:
    """! @brief Subtract Cartesian vectors.

    @param left Minuend vector.
    @param right Subtrahend in the same frame and units.
    @return Componentwise difference.
    """
    return Vector3(left.x - right.x, left.y - right.y, left.z - right.z)


def calibrate_stationary(samples: Iterable[InertialSample]) -> MotionCalibration:
    """! @brief Estimate stationary biases using the original ORC gravity-magnitude model.

    @param samples Stationary body-axis accelerometer and gyroscope observations in SI units.
    @return Estimated acceleration and angular-rate biases and sample count.
    """
    count = 0
    ax = ay = az = gx = gy = gz = 0.0
    for sample in samples:
        a, g = sample.acceleration_mps2, sample.angular_velocity_rad_s
        ax += a.x
        ay += a.y
        az += a.z
        gx += g.x
        gy += g.y
        gz += g.z
        count += 1
    if count == 0:
        raise ValueError("At least one sample is required")
    average = Vector3(ax / count, ay / count, az / count)
    magnitude = math.hypot(average.x, average.y, average.z)
    if magnitude <= 1e-9:
        raise RuntimeError("stationary calibration measured no gravity vector")
    scale = STANDARD_GRAVITY_MPS2 / magnitude
    expected = Vector3(average.x * scale, average.y * scale, average.z * scale)
    return MotionCalibration(
        subtract(average, expected), Vector3(gx / count, gy / count, gz / count), count
    )


def correct_motion(sample: InertialSample, calibration: MotionCalibration | None) -> InertialSample:
    """! @brief Subtract calibrated sensor biases without modifying the raw sample.

    @param sample Raw body-axis inertial observation.
    @param calibration Optional stationary bias estimate.
    @return Bias-corrected inertial observation.
    """
    if calibration is None:
        return sample
    return InertialSample(
        subtract(sample.acceleration_mps2, calibration.acceleration_bias_mps2),
        subtract(sample.angular_velocity_rad_s, calibration.angular_velocity_bias_rad_s),
    )


def remove_gravity(acceleration: Vector3, pitch_rad: float, roll_rad: float) -> Vector3:
    """! @brief Remove estimated gravity using the original ORC tilt convention.

    @param acceleration Body-axis acceleration in meters per second squared.
    @param pitch_rad Pitch in radians.
    @param roll_rad Roll in radians.
    @return Body-axis gravity-compensated acceleration in meters per second squared.
    """
    pitch, roll = pitch_rad, roll_rad
    g = STANDARD_GRAVITY_MPS2
    return subtract(
        acceleration,
        Vector3(
            -g * math.sin(pitch),
            g * math.sin(roll) * math.cos(pitch),
            g * math.cos(roll) * math.cos(pitch),
        ),
    )


class InertialEstimator:
    """! @brief Estimate navigation state without owning sensors, clocks or threads."""

    def __init__(self, estimator: OrientationEstimatorIf | None = None) -> None:
        """! @brief Initialize the hardware-independent estimator.

        @param self Estimator instance.
        @param estimator Optional orientation estimator implementation.
        """
        self._estimator = (
            estimator if estimator is not None else ComplementaryOrientationEstimator()
        )
        self._calibration: MotionCalibration | None = None

    def start(self, sample: InertialSample, calibration: MotionCalibration | None = None) -> None:
        """! @brief Initialize from a sample and optional stationary calibration.

        @param self Estimator instance.
        @param sample Initial body-axis inertial observation.
        @param calibration Optional stationary bias estimate.
        """
        self._calibration = calibration
        self._estimator.start(correct_motion(sample, calibration).acceleration_mps2)

    def stop(self) -> None:
        """! @brief Stop the underlying orientation estimator.

        @param self Estimator instance.
        """
        self._estimator.stop()

    def reset_heading(self, heading_rad: float = 0.0) -> None:
        """! @brief Reset the relative heading reference.

        @param self Estimator instance.
        @param heading_rad Relative heading in radians.
        """
        self._estimator.reset_heading(heading_rad)

    def update(
        self,
        sample: InertialSample,
        elapsed_s: float,
        timestamp: datetime,
        *,
        position: PositionState | None = None,
        ground_motion: GroundMotionState | None = None,
    ) -> NavigationState:
        """! @brief Compute one navigation solution from caller-supplied measurements.

        @param self Running estimator.
        @param sample Raw body-axis inertial observation.
        @param elapsed_s Nonnegative integration interval in seconds.
        @param timestamp Caller-supplied observation datetime.
        @param position Optional normalized position observation.
        @param ground_motion Optional normalized ground-motion observation.
        @return Navigation state containing attitude and inertial measurements.
        """
        if not math.isfinite(elapsed_s) or elapsed_s < 0:
            raise ValueError("Invalid elapsed time")
        corrected = correct_motion(sample, self._calibration)
        attitude = self._estimator.update(
            corrected.acceleration_mps2, corrected.angular_velocity_rad_s, elapsed_s
        )
        return NavigationState(
            timestamp,
            attitude.heading_rad,
            attitude.pitch_rad,
            attitude.roll_rad,
            sample.acceleration_mps2,
            remove_gravity(corrected.acceleration_mps2, attitude.pitch_rad, attitude.roll_rad),
            corrected.angular_velocity_rad_s,
            position,
            ground_motion,
        )
