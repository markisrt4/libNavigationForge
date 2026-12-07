"""Generic unit quaternion rotations."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Quaternion:
    """Unit quaternion in scalar-first order, representing an active rotation."""

    w: float
    x: float
    y: float
    z: float

    def __post_init__(self) -> None:
        norm = math.hypot(self.w, self.x, self.y, self.z)
        if not math.isfinite(norm) or norm == 0:
            raise ValueError("Invalid quaternion")
        for name in ("w", "x", "y", "z"):
            object.__setattr__(self, name, getattr(self, name) / norm)

    @classmethod
    def from_euler(cls, roll_rad: float, pitch_rad: float, yaw_rad: float) -> Quaternion:
        """Construct an active Z-Y-X rotation from radians."""
        cr, sr = math.cos(roll_rad / 2), math.sin(roll_rad / 2)
        cp, sp = math.cos(pitch_rad / 2), math.sin(pitch_rad / 2)
        cy, sy = math.cos(yaw_rad / 2), math.sin(yaw_rad / 2)
        return cls(
            cr * cp * cy + sr * sp * sy,
            sr * cp * cy - cr * sp * sy,
            cr * sp * cy + sr * cp * sy,
            cr * cp * sy - sr * sp * cy,
        )

    def conjugate(self) -> Quaternion:
        """Return the inverse rotation."""
        return Quaternion(self.w, -self.x, -self.y, -self.z)

    def compose(self, other: Quaternion) -> Quaternion:
        """Apply other, then this rotation."""
        a, b, c, d = self.w, self.x, self.y, self.z
        e, f, g, h = other.w, other.x, other.y, other.z
        return Quaternion(
            a * e - b * f - c * g - d * h,
            a * f + b * e + c * h - d * g,
            a * g - b * h + c * e + d * f,
            a * h + b * g - c * f + d * e,
        )

    def slerp(self, other: Quaternion, fraction: float) -> Quaternion:
        """Interpolate along the shortest rotation arc."""
        if not 0 <= fraction <= 1:
            raise ValueError("Fraction must be between zero and one")
        a = (self.w, self.x, self.y, self.z)
        b = (other.w, other.x, other.y, other.z)
        dot = sum(x * y for x, y in zip(a, b, strict=True))
        if dot < 0:
            b = (-b[0], -b[1], -b[2], -b[3])
            dot = -dot
        if dot > 0.9995:
            return Quaternion(*(x + fraction * (y - x) for x, y in zip(a, b, strict=True)))
        angle = math.acos(min(1.0, dot))
        left = math.sin((1 - fraction) * angle) / math.sin(angle)
        right = math.sin(fraction * angle) / math.sin(angle)
        return Quaternion(*(left * x + right * y for x, y in zip(a, b, strict=True)))

    def rotate(self, x: float, y: float, z: float) -> tuple[float, float, float]:
        """Rotate a Cartesian vector without normalizing its magnitude."""
        tx = 2 * (self.y * z - self.z * y)
        ty = 2 * (self.z * x - self.x * z)
        tz = 2 * (self.x * y - self.y * x)
        return (
            x + self.w * tx + self.y * tz - self.z * ty,
            y + self.w * ty + self.z * tx - self.x * tz,
            z + self.w * tz + self.x * ty - self.y * tx,
        )

    def to_euler(self) -> tuple[float, float, float]:
        """Return roll, pitch and yaw in radians; roll is zero at gimbal lock."""
        w, x, y, z = self.w, self.x, self.y, self.z
        sine = 2 * (w * y - z * x)
        if abs(sine) >= 1 - 1e-12:
            return 0.0, math.copysign(math.pi / 2, sine), 2 * math.atan2(z, w)
        return (
            math.atan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y)),
            math.asin(sine),
            math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z)),
        )
