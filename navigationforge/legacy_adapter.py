"""! @brief Explicit conversion from legacy geographic telemetry to generic motion."""

import math

from navigationforge.geospatial import GeoPoint
from navigationforge.gnss import has_usable_position
from navigationforge.kinematics import MotionSample
from navigationforge.navigation_state import PositionState


def position_to_motion(position: PositionState, *, object_id: str) -> MotionSample | None:
    """! @brief Convert a fresh fix; leave altitude datum and vertical velocity unknown.

    @param position Legacy position report with a timezone-aware timestamp.
    @param object_id Identifier of the observed object.
    @return Motion sample with source and receipt time, or None for an unusable fix.
    """
    if not has_usable_position(position):
        return None
    lat, lon = position.latitude_rad, position.longitude_rad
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
        GeoPoint(lat, lon, altitude),
    )


def horizontal_velocity(speed_mps: float, course_rad: float) -> tuple[float, float]:
    """! @brief Return north/east components without inventing a vertical measurement.

    @param speed_mps Finite nonnegative ground speed in meters per second.
    @param course_rad True course clockwise from north in radians.
    @return North and east velocities in meters per second, in that order.
    """
    if not math.isfinite(speed_mps) or speed_mps < 0 or not math.isfinite(course_rad):
        raise ValueError("Invalid horizontal motion")
    course = course_rad
    return speed_mps * math.cos(course), speed_mps * math.sin(course)
