"""Hardware-independent stationary calibration and inertial estimation."""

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
    """Body-axis accelerometer and gyroscope measurements in SI units."""

    acceleration_mps2: Vector3
    angular_velocity_rad_s: Vector3


def subtract(left: Vector3, right: Vector3) -> Vector3:
    """Subtract Cartesian vectors."""
    return Vector3(left.x - right.x, left.y - right.y, left.z - right.z)


def calibrate_stationary(samples: Iterable[InertialSample]) -> MotionCalibration:
    """Estimate stationary biases using the original ORC gravity-magnitude model."""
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
    """Subtract calibrated sensor biases without modifying the raw sample."""
    if calibration is None:
        return sample
    return InertialSample(
        subtract(sample.acceleration_mps2, calibration.acceleration_bias_mps2),
        subtract(sample.angular_velocity_rad_s, calibration.angular_velocity_bias_rad_s),
    )


def remove_gravity(acceleration: Vector3, pitch_deg: float, roll_deg: float) -> Vector3:
    """Remove estimated gravity using the original ORC tilt convention."""
    pitch, roll = math.radians(pitch_deg), math.radians(roll_deg)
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
    """Estimate navigation state without owning sensors, clocks or threads."""

    def __init__(self, estimator: OrientationEstimatorIf | None = None) -> None:
        self._estimator = (
            estimator if estimator is not None else ComplementaryOrientationEstimator()
        )
        self._calibration: MotionCalibration | None = None

    def start(self, sample: InertialSample, calibration: MotionCalibration | None = None) -> None:
        """Initialize from a sample and optional stationary calibration."""
        self._calibration = calibration
        self._estimator.start(correct_motion(sample, calibration).acceleration_mps2)

    def stop(self) -> None:
        """Stop the underlying orientation estimator."""
        self._estimator.stop()

    def reset_heading(self, heading_deg: float = 0.0) -> None:
        """Reset the relative heading reference."""
        self._estimator.reset_heading(heading_deg)

    def update(
        self,
        sample: InertialSample,
        elapsed_s: float,
        timestamp: datetime,
        *,
        position: PositionState | None = None,
        ground_motion: GroundMotionState | None = None,
    ) -> NavigationState:
        """Compute one navigation solution from caller-supplied measurements."""
        if not math.isfinite(elapsed_s) or elapsed_s < 0:
            raise ValueError("Invalid elapsed time")
        corrected = correct_motion(sample, self._calibration)
        attitude = self._estimator.update(
            corrected.acceleration_mps2, corrected.angular_velocity_rad_s, elapsed_s
        )
        return NavigationState(
            timestamp,
            attitude.heading_deg,
            attitude.pitch_deg,
            attitude.roll_deg,
            sample.acceleration_mps2,
            remove_gravity(corrected.acceleration_mps2, attitude.pitch_deg, attitude.roll_deg),
            corrected.angular_velocity_rad_s,
            position,
            ground_motion,
        )
