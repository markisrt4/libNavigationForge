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
        latitude_deg=report.latitude,
        longitude_deg=report.longitude,
        altitude_m=report.altitude,
        speed_mps=report.speed,
        course_deg=report.track,
        fix_mode=report.mode,
        satellites_visible=report.satellites_visible,
        satellites_used=report.satellites_used,
        source=source,
    )


def has_usable_position(position: PositionState) -> bool:
    """Apply ORC's fresh host-position eligibility rules."""
    lat, lon = position.latitude_deg, position.longitude_deg
    return (
        not position.is_cached
        and position.has_fix
        and lat is not None
        and lon is not None
        and math.isfinite(lat)
        and math.isfinite(lon)
        and -90 <= lat <= 90
        and -180 <= lon <= 180
    )
