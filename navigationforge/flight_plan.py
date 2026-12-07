"""Informational aviation waypoint sequencing and leg geometry."""

import math
from dataclasses import dataclass

from navigationforge.geospatial import (
    EARTH_RADIUS_M,
    GeoPoint,
    distance_m,
    initial_bearing_rad,
    wrap_angle,
)


@dataclass(frozen=True, slots=True)
class LegProgress:
    """Signed cross-track and along-track distances, plus direct-to ETA."""

    cross_track_m: float
    along_track_m: float
    remaining_m: float
    eta_s: float | None


def leg_progress(
    start: GeoPoint, end: GeoPoint, position: GeoPoint, ground_speed_m_s: float | None = None
) -> LegProgress:
    """Compute spherical leg geometry; positive cross-track is right of course."""
    course = initial_bearing_rad(start, end)
    arc = distance_m(start, position) / EARTH_RADIUS_M
    delta = 0.0 if arc < 1e-15 else wrap_angle(initial_bearing_rad(start, position) - course)
    cross = math.asin(max(-1.0, min(1.0, math.sin(arc) * math.sin(delta))))
    along = math.atan2(math.sin(arc) * math.cos(delta), math.cos(arc))
    remaining = distance_m(position, end)
    eta = None
    if ground_speed_m_s is not None:
        if not math.isfinite(ground_speed_m_s) or ground_speed_m_s < 0:
            raise ValueError("Invalid ground speed")
        if ground_speed_m_s > 0:
            eta = remaining / ground_speed_m_s
    return LegProgress(cross * EARTH_RADIUS_M, along * EARTH_RADIUS_M, remaining, eta)


@dataclass(frozen=True, slots=True)
class FlightPlan:
    """Ordered geographic waypoints; no automatic safety-critical guidance."""

    waypoints: tuple[GeoPoint, ...]

    def __post_init__(self) -> None:
        if len(self.waypoints) < 2:
            raise ValueError("At least two waypoints are required")
        for start, end in zip(self.waypoints, self.waypoints[1:], strict=False):
            initial_bearing_rad(start, end)

    def progress(
        self, leg_index: int, position: GeoPoint, ground_speed_m_s: float | None = None
    ) -> LegProgress:
        """Evaluate an explicitly selected leg."""
        if not 0 <= leg_index < len(self.waypoints) - 1:
            raise IndexError("Invalid leg index")
        return leg_progress(
            self.waypoints[leg_index],
            self.waypoints[leg_index + 1],
            position,
            ground_speed_m_s,
        )
