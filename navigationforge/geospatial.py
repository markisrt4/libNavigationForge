"""Geographic coordinates and spherical navigation calculations."""

import math
from dataclasses import dataclass
from enum import Enum

EARTH_RADIUS_M = 6_371_008.8


class AltitudeReference(Enum):
    """Reference surface for an altitude measurement."""

    ELLIPSOID = "ellipsoid"
    MEAN_SEA_LEVEL = "mean_sea_level"
    PRESSURE = "pressure"
    UNKNOWN = "unknown"


def wrap_angle(angle_rad: float) -> float:
    """Normalize a finite angle to [-pi, pi)."""
    if not math.isfinite(angle_rad):
        raise ValueError("Angle must be finite")
    return (angle_rad + math.pi) % math.tau - math.pi


@dataclass(frozen=True, slots=True)
class GeoPoint:
    """WGS84 latitude and longitude in radians, optional altitude in meters."""

    latitude_rad: float
    longitude_rad: float
    altitude_m: float | None = None
    altitude_reference: AltitudeReference = AltitudeReference.UNKNOWN

    def __post_init__(self) -> None:
        if not math.isfinite(self.latitude_rad) or abs(self.latitude_rad) > math.pi / 2:
            raise ValueError("Invalid latitude")
        object.__setattr__(self, "longitude_rad", wrap_angle(self.longitude_rad))
        if self.altitude_m is not None and not math.isfinite(self.altitude_m):
            raise ValueError("Invalid altitude")


def distance_m(first: GeoPoint, second: GeoPoint) -> float:
    """Return spherical surface distance, excluding altitude."""
    dlat = second.latitude_rad - first.latitude_rad
    dlon = wrap_angle(second.longitude_rad - first.longitude_rad)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(first.latitude_rad) * math.cos(second.latitude_rad) * math.sin(dlon / 2) ** 2
    )
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(min(1.0, max(0.0, a))))


def initial_bearing_rad(first: GeoPoint, second: GeoPoint) -> float:
    """Return initial true bearing; coincident or antipodal points are undefined."""
    dlon = wrap_angle(second.longitude_rad - first.longitude_rad)
    y = math.sin(dlon) * math.cos(second.latitude_rad)
    x = (
        math.cos(first.latitude_rad) * math.sin(second.latitude_rad)
        - math.sin(first.latitude_rad) * math.cos(second.latitude_rad) * math.cos(dlon)
    )
    if math.hypot(x, y) < 1e-15:
        raise ValueError("Bearing is undefined")
    return math.atan2(y, x) % math.tau


def destination(start: GeoPoint, bearing_rad: float, distance: float) -> GeoPoint:
    """Project a point along a spherical great circle."""
    if not math.isfinite(distance) or distance < 0:
        raise ValueError("Distance must be finite and nonnegative")
    bearing = wrap_angle(bearing_rad)
    arc = distance / EARTH_RADIUS_M
    lat = start.latitude_rad
    value = math.sin(lat) * math.cos(arc) + math.cos(lat) * math.sin(arc) * math.cos(bearing)
    target_lat = math.asin(max(-1.0, min(1.0, value)))
    target_lon = start.longitude_rad + math.atan2(
        math.sin(bearing) * math.sin(arc) * math.cos(lat),
        math.cos(arc) - math.sin(lat) * math.sin(target_lat),
    )
    return GeoPoint(target_lat, target_lon, start.altitude_m, start.altitude_reference)
