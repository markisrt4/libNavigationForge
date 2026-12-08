"""! @brief Horizontal wind triangle for informational flight planning."""

import math
from dataclasses import dataclass

from navigationforge.geospatial import wrap_angle


@dataclass(frozen=True, slots=True)
class WindSolution:
    """! @brief True heading and resulting along-course ground speed."""

    heading_rad: float
    ground_speed_m_s: float


def wind_corrected_course(
    course_rad: float, true_airspeed_m_s: float, wind_north_m_s: float, wind_east_m_s: float
) -> WindSolution | None:
    """! @brief Solve a wind triangle; wind components point toward motion, not from.

    @param course_rad Desired true ground course in radians.
    @param true_airspeed_m_s Positive true airspeed in meters per second.
    @param wind_north_m_s Northward wind velocity in meters per second.
    @param wind_east_m_s Eastward wind velocity in meters per second.
    @return True heading and positive along-course speed, or None if infeasible.
    """
    if (
        not all(
            math.isfinite(v) for v in (course_rad, true_airspeed_m_s, wind_north_m_s, wind_east_m_s)
        )
        or true_airspeed_m_s <= 0
    ):
        raise ValueError("Invalid wind triangle")
    along = wind_north_m_s * math.cos(course_rad) + wind_east_m_s * math.sin(course_rad)
    cross = -wind_north_m_s * math.sin(course_rad) + wind_east_m_s * math.cos(course_rad)
    if abs(cross) > true_airspeed_m_s:
        return None
    correction = math.asin(-cross / true_airspeed_m_s)
    speed = true_airspeed_m_s * math.cos(correction) + along
    if speed <= 1e-12:
        return None
    return WindSolution(wrap_angle(course_rad + correction) % math.tau, speed)
