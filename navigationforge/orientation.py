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
