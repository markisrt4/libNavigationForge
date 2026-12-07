"""Aviation-specific motion estimates, not certified flight guidance."""

import math

from navigationforge.orientation import Quaternion


def estimate_attitude(
    ground_speed_m_s: float,
    climb_rate_m_s: float,
    track_rad: float,
    turn_rate_rad_s: float,
) -> Quaternion:
    """Estimate body-to-NED attitude using flight-path and coordinated-turn assumptions."""
    if not all(
        math.isfinite(v)
        for v in (ground_speed_m_s, climb_rate_m_s, track_rad, turn_rate_rad_s)
    ) or ground_speed_m_s <= 0:
        raise ValueError("A finite positive ground speed and finite rates are required")
    pitch = math.atan2(climb_rate_m_s, ground_speed_m_s)
    roll = math.atan2(ground_speed_m_s * turn_rate_rad_s, 9.80665)
    return Quaternion.from_euler(roll, pitch, track_rad)
