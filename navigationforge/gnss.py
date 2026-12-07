"""Receiver-independent normalization of GNSS position reports."""

import math
from datetime import datetime
from typing import Protocol

from navigationforge.navigation_state import PositionState


class GnssReport(Protocol):
    """Structural interface matching the existing ORC GPS report."""

    @property
    def latitude(self) -> float | None: ...
    @property
    def longitude(self) -> float | None: ...
    @property
    def altitude(self) -> float | None: ...
    @property
    def speed(self) -> float | None: ...
    @property
    def track(self) -> float | None: ...
    @property
    def mode(self) -> int | None: ...
    @property
    def satellites_visible(self) -> int | None: ...
    @property
    def satellites_used(self) -> int | None: ...


def normalize_report(report: GnssReport, *, source: str, received_at: datetime) -> PositionState:
    """Translate a receiver report without opening or controlling the receiver."""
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
    """Apply ORC's fresh host-position eligibility rules."""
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
