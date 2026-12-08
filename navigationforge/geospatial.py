"""! @brief Geographic coordinates and spherical navigation calculations."""

import math
from dataclasses import dataclass, replace
from enum import Enum
from typing import Protocol

EARTH_RADIUS_M = 6_371_008.8


class AltitudeReference(Enum):
    """! @brief Reference surface for an altitude measurement."""

    ELLIPSOID = "ellipsoid"
    MEAN_SEA_LEVEL = "mean_sea_level"
    PRESSURE = "pressure"
    UNKNOWN = "unknown"


def wrap_angle(angle_rad: float) -> float:
    """! @brief Normalize a finite angle to [-pi, pi).

    @param angle_rad Finite angle in radians.
    @return Equivalent angle in [-pi, pi).
    """
    if not math.isfinite(angle_rad):
        raise ValueError("Angle must be finite")
    if -math.pi <= angle_rad < math.pi:
        return angle_rad
    return (angle_rad + math.pi) % math.tau - math.pi


@dataclass(frozen=True, slots=True)
class GeoPoint:
    """! @brief WGS84 latitude and longitude in radians, optional altitude in meters."""

    latitude_rad: float
    longitude_rad: float
    altitude_m: float | None = None
    altitude_reference: AltitudeReference = AltitudeReference.UNKNOWN

    def __post_init__(self) -> None:
        """! @brief Validate the initialized instance.

        @param self Geographic point whose coordinates are validated and normalized.
        """
        if not math.isfinite(self.latitude_rad) or abs(self.latitude_rad) > math.pi / 2:
            raise ValueError("Invalid latitude")
        object.__setattr__(self, "longitude_rad", wrap_angle(self.longitude_rad))
        if self.altitude_m is not None and not math.isfinite(self.altitude_m):
            raise ValueError("Invalid altitude")

    @classmethod
    def from_degrees(
        cls,
        latitude_deg: float,
        longitude_deg: float,
        altitude_m: float | None = None,
        altitude_reference: AltitudeReference = AltitudeReference.UNKNOWN,
    ) -> "GeoPoint":
        """! @brief Convert a degree-based geographic input at an external boundary.

        @param cls Geographic point class.
        @param latitude_deg WGS84 latitude in degrees.
        @param longitude_deg WGS84 longitude in degrees.
        @param altitude_m Optional altitude in meters.
        @param altitude_reference Reference surface of the altitude.
        @return Geographic point with angular coordinates in radians.
        """
        if not -180 <= longitude_deg <= 180:
            raise ValueError("Invalid longitude in degrees")
        return cls(
            math.radians(latitude_deg),
            math.radians(longitude_deg),
            altitude_m,
            altitude_reference,
        )


class GeographicCoordinates(Protocol):
    """! @brief Read-only geographic coordinates sufficient for surface calculations."""

    @property
    def latitude_rad(self) -> float:
        """! @brief WGS84 latitude in radians.

        @param self Geographic coordinate provider.
        @return WGS84 latitude in radians.
        """
        ...

    @property
    def longitude_rad(self) -> float:
        """! @brief WGS84 longitude in radians.

        @param self Geographic coordinate provider.
        @return WGS84 longitude in radians.
        """
        ...


def distance_m(first: GeographicCoordinates, second: GeographicCoordinates) -> float:
    """! @brief Return spherical surface distance, excluding altitude.

    @param first Geographic origin.
    @param second Geographic destination.
    @return Spherical surface distance in meters.
    """
    dlat = second.latitude_rad - first.latitude_rad
    dlon = wrap_angle(second.longitude_rad - first.longitude_rad)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(first.latitude_rad) * math.cos(second.latitude_rad) * math.sin(dlon / 2) ** 2
    )
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(min(1.0, max(0.0, a))))


def initial_bearing_rad(first: GeographicCoordinates, second: GeographicCoordinates) -> float:
    """! @brief Return initial true bearing; coincident or antipodal points are undefined.

    @param first Geographic origin.
    @param second Geographic destination.
    @return Initial true bearing clockwise from north in radians.
    """
    dlon = wrap_angle(second.longitude_rad - first.longitude_rad)
    y = math.sin(dlon) * math.cos(second.latitude_rad)
    x = math.cos(first.latitude_rad) * math.sin(second.latitude_rad) - math.sin(
        first.latitude_rad
    ) * math.cos(second.latitude_rad) * math.cos(dlon)
    if math.hypot(x, y) < 1e-15:
        raise ValueError("Bearing is undefined")
    return math.atan2(y, x) % math.tau


def destination(start: GeoPoint, bearing_rad: float, distance_m: float) -> GeoPoint:
    """! @brief Project a point along a spherical great circle.

    @param start Geographic origin.
    @param bearing_rad True bearing clockwise from north in radians.
    @param distance_m Nonnegative spherical surface distance in meters.
    @return Projected point retaining the origin altitude and reference.
    """
    if not math.isfinite(distance_m) or distance_m < 0:
        raise ValueError("Distance must be finite and nonnegative")
    bearing = wrap_angle(bearing_rad)
    arc = distance_m / EARTH_RADIUS_M
    lat = start.latitude_rad
    value = math.sin(lat) * math.cos(arc) + math.cos(lat) * math.sin(arc) * math.cos(bearing)
    target_lat = math.asin(max(-1.0, min(1.0, value)))
    target_lon = start.longitude_rad + math.atan2(
        math.sin(bearing) * math.sin(arc) * math.cos(lat),
        math.cos(arc) - math.sin(lat) * math.sin(target_lat),
    )
    return GeoPoint(target_lat, target_lon, start.altitude_m, start.altitude_reference)


def interpolate_position(first: GeoPoint, second: GeoPoint, fraction: float) -> GeoPoint:
    """! @brief Interpolate along the minor arc, with altitude only for matching references.

    @param first Starting geographic point.
    @param second Ending geographic point.
    @param fraction Dimensionless interpolation fraction in [0, 1].
    @return Minor-arc point with altitude interpolated only for matching references.
    """
    if not 0 <= fraction <= 1:
        raise ValueError("Interpolation fraction must be in [0, 1]")
    if fraction == 0:
        return first
    if fraction == 1:
        return second
    length_m = distance_m(first, second)
    point = (
        first
        if length_m < 1e-8
        else destination(first, initial_bearing_rad(first, second), length_m * fraction)
    )
    if (
        first.altitude_reference == second.altitude_reference
        and first.altitude_m is not None
        and second.altitude_m is not None
    ):
        altitude_m = first.altitude_m + (second.altitude_m - first.altitude_m) * fraction
        return replace(point, altitude_m=altitude_m)
    return replace(point, altitude_m=None, altitude_reference=AltitudeReference.UNKNOWN)
