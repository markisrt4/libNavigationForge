"""Explicit conversion from legacy geographic telemetry to generic motion."""

import math

from navigationforge.geospatial import GeoPoint
from navigationforge.gnss import has_usable_position
from navigationforge.kinematics import MotionSample
from navigationforge.navigation_state import PositionState


def position_to_motion(position: PositionState, *, object_id: str) -> MotionSample | None:
    """Convert a fresh fix; leave altitude datum and vertical velocity unknown."""
    if not has_usable_position(position):
        return None
    lat, lon = position.latitude_deg, position.longitude_deg
    assert lat is not None and lon is not None
    if position.received_at.utcoffset() is None:
        raise ValueError("Position timestamp must be timezone-aware")
    altitude = position.altitude_m
    if altitude is not None and not math.isfinite(altitude):
        altitude = None
    # A horizontal speed/course does not establish a three-dimensional velocity.
    return MotionSample(
        object_id,
        position.source,
        position.received_at.timestamp(),
        GeoPoint(math.radians(lat), math.radians(lon), altitude),
    )


def horizontal_velocity(speed_mps: float, course_deg: float) -> tuple[float, float]:
    """Return north/east components without inventing a vertical measurement."""
    if not math.isfinite(speed_mps) or speed_mps < 0 or not math.isfinite(course_deg):
        raise ValueError("Invalid horizontal motion")
    course = math.radians(course_deg)
    return speed_mps * math.cos(course), speed_mps * math.sin(course)
