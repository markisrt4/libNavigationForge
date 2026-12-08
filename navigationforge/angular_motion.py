"""! @brief Body-relative angular motion integration."""

import math

from navigationforge.kinematics import Vector3
from navigationforge.orientation import Quaternion


def integrate_orientation(
    orientation: Quaternion,
    rate: Vector3,
    dt_s: float,
    acceleration: Vector3 | None = None,
) -> Quaternion:
    """! @brief Integrate body-axis rates using bounded midpoint rotation steps.

    @param orientation Initial body orientation quaternion.
    @param rate Body-axis angular velocity in radians per second.
    @param dt_s Integration interval in seconds, between zero and sixty.
    @param acceleration Optional body-axis angular acceleration in radians per second squared.
    @return Integrated orientation quaternion.
    """
    if not math.isfinite(dt_s) or not 0 <= dt_s <= 60:
        raise ValueError("Invalid integration interval")
    steps = max(1, math.ceil(dt_s / 0.02))
    step = dt_s / steps
    result = orientation
    for index in range(steps):
        t = (index + 0.5) * step
        x, y, z = rate.x, rate.y, rate.z
        if acceleration is not None:
            x += acceleration.x * t
            y += acceleration.y * t
            z += acceleration.z * t
        magnitude = math.hypot(x, y, z)
        if magnitude:
            half = magnitude * step / 2
            scale = math.sin(half) / magnitude
            result = result.compose(Quaternion(math.cos(half), x * scale, y * scale, z * scale))
    return result
