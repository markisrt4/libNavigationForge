"""! @brief Receiver-independent normalization of GNSS position reports."""

import math
from datetime import datetime
from typing import Protocol

from navigationforge.navigation_state import PositionState


class GnssReport(Protocol):
    """! @brief Structural interface matching the existing ORC GPS report."""

    @property
    def latitude(self) -> float | None:
        """! @brief Expose latitude in degrees.

        @param self Receiver report.
        @return Latitude in degrees, or None if unavailable.
        """
        ...

    @property
    def longitude(self) -> float | None:
        """! @brief Expose longitude in degrees.

        @param self Receiver report.
        @return Longitude in degrees, or None if unavailable.
        """
        ...

    @property
    def altitude(self) -> float | None:
        """! @brief Expose altitude in meters.

        @param self Receiver report.
        @return Altitude in meters, or None if unavailable.
        """
        ...

    @property
    def speed(self) -> float | None:
        """! @brief Expose ground speed in meters per second.

        @param self Receiver report.
        @return Ground speed in meters per second, or None if unavailable.
        """
        ...

    @property
    def track(self) -> float | None:
        """! @brief Expose track in degrees.

        @param self Receiver report.
        @return Track in degrees, or None if unavailable.
        """
        ...

    @property
    def mode(self) -> int | None:
        """! @brief Expose receiver fix mode.

        @param self Receiver report.
        @return Receiver fix mode, or None if unavailable.
        """
        ...

    @property
    def satellites_visible(self) -> int | None:
        """! @brief Expose visible satellite count.

        @param self Receiver report.
        @return Visible satellite count, or None if unavailable.
        """
        ...

    @property
    def satellites_used(self) -> int | None:
        """! @brief Expose satellite count used in the fix.

        @param self Receiver report.
        @return Satellite count used in the fix, or None if unavailable.
        """
        ...


def normalize_report(report: GnssReport, *, source: str, received_at: datetime) -> PositionState:
    """! @brief Translate a receiver report without opening or controlling the receiver.

    @param report Receiver report with coordinates and track in degrees, altitude in meters and speed in meters per second.
    @param source Receiver source identifier.
    @param received_at Caller-supplied reception datetime.
    @return Normalized position state with angles in radians.
    """
    return PositionState(
        received_at=received_at,
        latitude_rad=math.radians(report.latitude) if report.latitude is not None else None,
        longitude_rad=math.radians(report.longitude) if report.longitude is not None else None,
        altitude_m=report.altitude,
        speed_mps=report.speed,
        course_rad=math.radians(report.track) if report.track is not None else None,
        fix_mode=report.mode,
        satellites_visible=report.satellites_visible,
        satellites_used=report.satellites_used,
        source=source,
    )


def has_usable_position(position: PositionState) -> bool:
    """! @brief Apply ORC's fresh host-position eligibility rules.

    @param position Normalized position observation.
    @return Whether the observation is uncached and has a valid geographic fix.
    """
    lat, lon = position.latitude_rad, position.longitude_rad
    return (
        not position.is_cached
        and position.has_fix
        and lat is not None
        and lon is not None
        and math.isfinite(lat)
        and math.isfinite(lon)
        and -math.pi / 2 <= lat <= math.pi / 2
        and -math.pi <= lon <= math.pi
    )
