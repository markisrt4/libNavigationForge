"""Geographic rectangles for spatial queries."""

import math
from dataclasses import dataclass

from navigationforge.geospatial import EARTH_RADIUS_M, GeographicCoordinates


@dataclass(frozen=True, slots=True)
class GeographicBounds:
    """A nonwrapping latitude and longitude rectangle in radians."""

    south_rad: float
    west_rad: float
    north_rad: float
    east_rad: float

    @classmethod
    def local(cls, center: GeographicCoordinates, radius_m: float) -> "GeographicBounds":
        """Approximate a local query rectangle clipped at the poles and date line."""
        if not math.isfinite(radius_m) or radius_m < 0:
            raise ValueError("Invalid radius")
        latitude_delta = radius_m / EARTH_RADIUS_M
        longitude_delta = latitude_delta / max(1.0e-6, abs(math.cos(center.latitude_rad)))
        return cls(
            max(-math.pi / 2, center.latitude_rad - latitude_delta),
            max(-math.pi, center.longitude_rad - longitude_delta),
            min(math.pi / 2, center.latitude_rad + latitude_delta),
            min(math.pi, center.longitude_rad + longitude_delta),
        )
