"""! @brief Deterministic local coordinated-turn flight simulation."""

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
    """! @brief Simulate a prescribed local ground-track turn with constant climb.

    @param origin Initial geographic position and altitude reference.
    @param object_id Identifier assigned to each simulated observation.
    @param start_s Initial timestamp in seconds on the caller's timebase.
    @param course_rad Initial true ground course in radians.
    @param speed_m_s Positive horizontal ground speed in meters per second.
    @param climb_m_s Upward speed in meters per second.
    @param turn_rad_s Signed course rate in radians per second.
    @param interval_s Positive sampling interval in seconds.
    @param count Number of observations to generate.
    @return Chronological simulated motion samples with estimated attitude.
    """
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
        if index + 1 < count:
            point = advance_turn(
                point,
                course_rad=course,
                speed_m_s=speed_m_s,
                climb_m_s=climb_m_s,
                turn_rad_s=turn_rad_s,
                elapsed_s=interval_s,
            )
    return tuple(samples)


def advance_turn(
    point: GeoPoint,
    *,
    course_rad: float,
    speed_m_s: float,
    climb_m_s: float,
    turn_rad_s: float,
    elapsed_s: float,
) -> GeoPoint:
    """! @brief Advance a coordinated turn by a caller-controlled interval in SI units.

    @param point Initial geographic position.
    @param course_rad Initial true ground course in radians.
    @param speed_m_s Positive horizontal speed in meters per second.
    @param climb_m_s Upward speed in meters per second.
    @param turn_rad_s Signed course rate in radians per second.
    @param elapsed_s Nonnegative elapsed interval in seconds.
    @return Advanced geographic position retaining the altitude reference.
    """
    if (
        not all(
            math.isfinite(value)
            for value in (course_rad, speed_m_s, climb_m_s, turn_rad_s, elapsed_s)
        )
        or speed_m_s <= 0
        or elapsed_s < 0
    ):
        raise ValueError("Invalid turn parameters")
    if elapsed_s == 0:
        return point
    half = turn_rad_s * elapsed_s / 2
    chord = speed_m_s * elapsed_s * (math.sin(half) / half if half else 1)
    bearing = course_rad + half
    if chord < 0:
        bearing += math.pi
    result = destination(point, bearing, abs(chord))
    if result.altitude_m is not None:
        result = replace(result, altitude_m=result.altitude_m + climb_m_s * elapsed_s)
    return result
