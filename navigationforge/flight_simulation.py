"""Deterministic local coordinated-turn flight simulation."""

import math
from dataclasses import replace

from navigationforge.aviation import estimate_attitude
from navigationforge.geospatial import GeoPoint, destination
from navigationforge.kinematics import MotionSample, Provenance, Vector3


def simulate_turn(
    origin: GeoPoint,
    *,
    object_id: str,
    start_s: float,
    course_rad: float,
    speed_m_s: float,
    climb_m_s: float,
    turn_rad_s: float,
    interval_s: float,
    count: int,
) -> tuple[MotionSample, ...]:
    """Simulate a prescribed local ground-track turn with constant climb."""
    if (
        not all(
            math.isfinite(v)
            for v in (start_s, course_rad, speed_m_s, climb_m_s, turn_rad_s, interval_s)
        )
        or speed_m_s <= 0
        or interval_s <= 0
        or count < 0
    ):
        raise ValueError("Invalid simulation parameters")
    point = origin
    samples: list[MotionSample] = []
    for index in range(count):
        t = index * interval_s
        course = course_rad + turn_rad_s * t
        attitude = estimate_attitude(speed_m_s, climb_m_s, course, turn_rad_s)
        samples.append(
            MotionSample(
                object_id,
                "flight_simulation",
                start_s + t,
                point,
                Vector3(speed_m_s * math.cos(course), speed_m_s * math.sin(course), -climb_m_s),
                Vector3(
                    -speed_m_s * turn_rad_s * math.sin(course),
                    speed_m_s * turn_rad_s * math.cos(course),
                    0,
                ),
                orientation=attitude,
                orientation_provenance=Provenance.ESTIMATED,
                position_provenance=Provenance.ESTIMATED,
                angular_velocity_rad_s=Vector3(*attitude.conjugate().rotate(0, 0, turn_rad_s)),
            )
        )
        mid = course + turn_rad_s * interval_s / 2
        half = turn_rad_s * interval_s / 2
        chord = speed_m_s * interval_s * (math.sin(half) / half if half else 1)
        point = destination(point, mid if chord >= 0 else mid + math.pi, abs(chord))
        if point.altitude_m is not None:
            point = replace(point, altitude_m=point.altitude_m + climb_m_s * interval_s)
    return tuple(samples)
