"""! @brief Local Cartesian covariance and independent motion-error propagation."""

import math
from dataclasses import dataclass

from navigationforge.kinematics import Vector3
from navigationforge.orientation import Quaternion


@dataclass(frozen=True, slots=True)
class Covariance3:
    """! @brief Symmetric positive semidefinite covariance in a declared external frame."""

    xx: float
    yy: float
    zz: float
    xy: float = 0.0
    xz: float = 0.0
    yz: float = 0.0

    def __post_init__(self) -> None:
        """! @brief Validate finite components and positive semidefiniteness.

        @param self Instance receiving the call.
        """
        a, b, c, d, e, f = self.xx, self.yy, self.zz, self.xy, self.xz, self.yz
        if not all(math.isfinite(v) for v in (a, b, c, d, e, f)) or min(a, b, c) < 0:
            raise ValueError("Invalid covariance")
        scale = max(a, b, c, abs(d), abs(e), abs(f))
        if scale == 0:
            return
        a, b, c, d, e, f = (v / scale for v in (a, b, c, d, e, f))
        if min(a * b - d * d, a * c - e * e, b * c - f * f) < -1e-12:
            raise ValueError("Covariance is not positive semidefinite")
        if a * b * c + 2 * d * e * f - a * f * f - b * e * e - c * d * d < -1e-12:
            raise ValueError("Covariance is not positive semidefinite")

    def apply(self, vector: Vector3) -> Vector3:
        """! @brief Multiply covariance by a vector.

        @param self Instance receiving the call.
        @param vector Cartesian vector in the same frame as the covariance.
        @return Matrix-vector product in the covariance frame.
        """
        x, y, z = vector.x, vector.y, vector.z
        return Vector3(
            self.xx * x + self.xy * y + self.xz * z,
            self.xy * x + self.yy * y + self.yz * z,
            self.xz * x + self.yz * y + self.zz * z,
        )

    def rotate(self, rotation: Quaternion) -> "Covariance3":
        """! @brief Transform covariance by R C R transpose.

        @param self Instance receiving the call.
        @param rotation Active rotation from the original frame to the output frame.
        @return Covariance matrix expressed in the rotated frame.
        """
        inverse = rotation.conjugate()
        a = Vector3(*inverse.rotate(1, 0, 0))
        b = Vector3(*inverse.rotate(0, 1, 0))
        c = Vector3(*inverse.rotate(0, 0, 1))

        def dot(u: Vector3, v: Vector3) -> float:
            w = self.apply(v)
            return u.x * w.x + u.y * w.y + u.z * w.z

        return Covariance3(
            max(0, dot(a, a)), max(0, dot(b, b)), max(0, dot(c, c)), dot(a, b), dot(a, c), dot(b, c)
        )


def propagate_position(
    position: Covariance3,
    velocity: Covariance3,
    dt_s: float,
    acceleration: Covariance3 | None = None,
) -> Covariance3:
    """! @brief Propagate independent errors in one fixed Cartesian frame.

    @param position Initial position covariance in square meters.
    @param velocity Initial velocity covariance in squared meters per squared second.
    @param dt_s Finite nonnegative propagation interval in seconds.
    @param acceleration Optional acceleration covariance in squared meters per fourth-power second.
    @return Propagated position covariance in square meters.
    """
    if not math.isfinite(dt_s) or dt_s < 0:
        raise ValueError("Invalid propagation interval")
    a = acceleration or Covariance3(0, 0, 0)

    def combine(p: float, v: float, acc: float) -> float:
        return p + dt_s**2 * v + dt_s**4 * acc / 4

    return Covariance3(
        combine(position.xx, velocity.xx, a.xx),
        combine(position.yy, velocity.yy, a.yy),
        combine(position.zz, velocity.zz, a.zz),
        combine(position.xy, velocity.xy, a.xy),
        combine(position.xz, velocity.xz, a.xz),
        combine(position.yz, velocity.yz, a.yz),
    )
