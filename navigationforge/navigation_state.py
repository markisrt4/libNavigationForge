# SPDX-FileCopyrightText: 2026 Mark G. Russell
# SPDX-License-Identifier: MIT

"""! @brief Navigation controller state types."""

from dataclasses import dataclass, field
from datetime import datetime, timezone

from navigationforge.kinematics import Vector3


@dataclass(frozen=True, slots=True)
class PositionState:
    """! @brief Represent the latest normalized geographic position report."""

    received_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    latitude_rad: float | None = None
    longitude_rad: float | None = None
    altitude_m: float | None = None
    # Transitional in-process compatibility. Public position messages omit
    # motion; new callers should use GroundMotionState instead.
    speed_mps: float | None = None
    course_rad: float | None = None
    fix_mode: int | None = None
    satellites_visible: int | None = None
    satellites_used: int | None = None
    accuracy_m: float | None = None
    source: str = "unknown"
    is_cached: bool = False

    @property
    def has_fix(self) -> bool:
        """! @brief Return whether the position state contains a usable fix.

        @param self Instance receiving the call.
        @return True if the reported fix mode is at least 2.
        """
        return self.fix_mode is not None and self.fix_mode >= 2


@dataclass(frozen=True, slots=True)
class GroundMotionState:
    """! @brief Represent motion measured relative to the Earth's surface."""

    received_at: datetime = field(default_factory=datetime.now)
    speed_mps: float | None = None
    course_rad: float | None = None
    speed_accuracy_mps: float | None = None
    course_accuracy_rad: float | None = None
    source: str = "unknown"


# Compatibility name for existing navigation consumers while callers migrate
# from GPS-specific terminology to provider-neutral position terminology.
GpsState = PositionState


@dataclass(frozen=True, slots=True)
class OrientationState:
    """! @brief Represent a normalized orientation report from any orientation source."""

    received_at: datetime = field(default_factory=datetime.now)
    heading_rad: float | None = None
    pitch_rad: float | None = None
    roll_rad: float | None = None
    absolute: bool | None = None
    source: str = "unknown"


@dataclass(frozen=True, slots=True)
class NavigationState:
    """! @brief Represent one vehicle navigation solution sample."""

    timestamp: datetime
    heading_rad: float
    pitch_rad: float
    roll_rad: float
    acceleration_mps2: Vector3
    linear_acceleration_mps2: Vector3
    angular_velocity_rad_s: Vector3
    position: PositionState | None = None
    ground_motion: GroundMotionState | None = None

    @property
    def gps(self) -> PositionState | None:
        """! @brief Compatibility alias for legacy callers expecting ``state.gps``.

        @param self Instance receiving the call.
        @return The current position report, or None if absent.
        """
        return self.position
