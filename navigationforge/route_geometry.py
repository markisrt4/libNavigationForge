"""Provider-independent geographic route geometry in SI units."""

import math
from dataclasses import dataclass
from itertools import pairwise

from navigationforge.geospatial import GeoPoint, destination, distance_m, initial_bearing_rad


@dataclass(frozen=True, slots=True)
class RouteGeometry:
    """Ordered geographic path and nominal traversal duration."""

    shape: tuple[GeoPoint, ...]
    duration_seconds: float

    def __post_init__(self) -> None:
        if (
            len(self.shape) < 2
            or not math.isfinite(self.duration_seconds)
            or self.duration_seconds < 0
        ):
            raise ValueError("Invalid route geometry")
        if self.length_m <= 0:
            raise ValueError("Route must have nonzero length")

    @property
    def length_m(self) -> float:
        """Return total spherical path length."""
        return sum(distance_m(a, b) for a, b in pairwise(self.shape))

    def position_at(self, progress_m: float) -> tuple[GeoPoint, float]:
        """Return geographic position and true course at clamped path progress."""
        if not math.isfinite(progress_m):
            raise ValueError("Invalid progress")
        remaining = max(0.0, progress_m)
        last = None
        for a, b in pairwise(self.shape):
            length = distance_m(a, b)
            if length < 1e-8:
                continue
            course = initial_bearing_rad(a, b)
            last = (b, course)
            if remaining <= length:
                return destination(a, course, remaining), course
            remaining -= length
        if last is None:
            raise ValueError("No traversable segment")
        return last
