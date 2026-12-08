"""! @brief Aviation-specific motion estimates, not certified flight guidance."""

import math
from dataclasses import replace

from navigationforge.geospatial import wrap_angle
from navigationforge.kinematics import MotionSample, Provenance, ReferenceFrame
from navigationforge.orientation import Quaternion


def estimate_attitude(
    ground_speed_m_s: float,
    climb_rate_m_s: float,
    track_rad: float,
    turn_rate_rad_s: float,
) -> Quaternion:
    """! @brief Estimate body-to-NED attitude using flight-path and coordinated-turn assumptions.

    @param ground_speed_m_s Positive horizontal ground speed in meters per second.
    @param climb_rate_m_s Upward velocity in meters per second.
    @param track_rad Ground track clockwise from true north in radians.
    @param turn_rate_rad_s Signed track change in radians per second.
    @return Estimated body-to-NED attitude quaternion.
    """
    if (
        not all(
            math.isfinite(v) for v in (ground_speed_m_s, climb_rate_m_s, track_rad, turn_rate_rad_s)
        )
        or ground_speed_m_s <= 0
    ):
        raise ValueError("A finite positive ground speed and finite rates are required")
    pitch = math.atan2(climb_rate_m_s, ground_speed_m_s)
    roll = math.atan2(ground_speed_m_s * turn_rate_rad_s, 9.80665)
    return Quaternion.from_euler(roll, pitch, track_rad)


def estimate_from_samples(previous: MotionSample, current: MotionSample) -> MotionSample:
    """! @brief Fill missing attitude from consecutive local ground-velocity observations.

    @param previous Earlier observation of the same object and source.
    @param current Later observation on the same seconds timebase.
    @return Current sample with estimated attitude when sufficient data exists, otherwise unchanged.
    """
    if (previous.object_id, previous.source_id) != (current.object_id, current.source_id):
        raise ValueError("Sample identity mismatch")
    dt = current.timestamp_s - previous.timestamp_s
    if dt <= 0:
        raise ValueError("Samples must be chronological")
    if current.orientation is not None:
        return current
    a, b = previous.velocity_m_s, current.velocity_m_s
    if a is None or b is None or previous.frame != current.frame:
        return current
    if current.frame == ReferenceFrame.NED:
        an, ae, bn, be, climb = a.x, a.y, b.x, b.y, -b.z
    elif current.frame == ReferenceFrame.ENU:
        an, ae, bn, be, climb = a.y, a.x, b.y, b.x, b.z
    else:
        return current
    speed = math.hypot(bn, be)
    if speed < 1 or math.hypot(an, ae) < 1:
        return current
    track = math.atan2(be, bn)
    turn = wrap_angle(track - math.atan2(ae, an)) / dt
    return replace(
        current,
        orientation=estimate_attitude(speed, climb, track, turn),
        orientation_frame=ReferenceFrame.NED,
        orientation_provenance=Provenance.ESTIMATED,
    )
