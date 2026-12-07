"""Deterministic constant-course motion samples."""

import math
from dataclasses import replace

from navigationforge.geospatial import GeoPoint, destination
from navigationforge.kinematics import MotionSample, ReferenceFrame, Vector3


def constant_course(
    origin: GeoPoint,
    *,
    object_id: str,
    start_s: float,
    course_rad: float,
    speed_m_s: float,
    climb_m_s: float,
    interval_s: float,
    count: int,
) -> tuple[MotionSample, ...]:
    """Generate reproducible samples on a spherical great-circle path."""
    if (
        not all(math.isfinite(v) for v in (start_s, course_rad, speed_m_s, climb_m_s, interval_s))
        or speed_m_s < 0
        or interval_s <= 0
        or count < 0
    ):
        raise ValueError("Invalid simulation parameters")
    samples = []
    for index in range(count):
        elapsed = index * interval_s
        point = destination(origin, course_rad, speed_m_s * elapsed)
        if point.altitude_m is not None:
            point = replace(point, altitude_m=point.altitude_m + climb_m_s * elapsed)
        # The local course changes along a great circle.
        reverse = course_rad
        if elapsed > 0 and speed_m_s > 0:
            from navigationforge.geospatial import initial_bearing_rad

            reverse = initial_bearing_rad(point, origin) + math.pi
        samples.append(
            MotionSample(
                object_id,
                "simulation",
                start_s + elapsed,
                point,
                Vector3(speed_m_s * math.cos(reverse), speed_m_s * math.sin(reverse), -climb_m_s),
                frame=ReferenceFrame.NED,
            )
        )
    return tuple(samples)
