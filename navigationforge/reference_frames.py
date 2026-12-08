"""! @brief WGS84 Earth-fixed coordinates and local tangent-frame vector rotations."""

import math

from navigationforge.geospatial import AltitudeReference, GeoPoint
from navigationforge.kinematics import ReferenceFrame, Vector3
from navigationforge.orientation import Quaternion

WGS84_A_M = 6378137.0
WGS84_E2 = 6.6943799901413165e-3


def geodetic_to_ecef(point: GeoPoint) -> Vector3:
    """! @brief Convert an ellipsoidal geographic position to ECEF meters.

    @param point WGS84 latitude and longitude in radians with ellipsoidal altitude in meters.
    @return Earth-centered, Earth-fixed Cartesian coordinates in meters.
    """
    if point.altitude_m is None or point.altitude_reference != AltitudeReference.ELLIPSOID:
        raise ValueError("Ellipsoidal altitude is required")
    lat, lon = point.latitude_rad, point.longitude_rad
    sin_lat, cos_lat = math.sin(lat), math.cos(lat)
    n = WGS84_A_M / math.sqrt(1 - WGS84_E2 * sin_lat**2)
    h = point.altitude_m
    return Vector3(
        (n + h) * cos_lat * math.cos(lon),
        (n + h) * cos_lat * math.sin(lon),
        (n * (1 - WGS84_E2) + h) * sin_lat,
    )


def ecef_vector_to_enu(vector: Vector3, origin: GeoPoint) -> Vector3:
    """! @brief Rotate an ECEF displacement or velocity into local ENU axes.

    @param vector Displacement or velocity in Earth-fixed axes.
    @param origin Geographic point defining the local tangent axes.
    @return East, north and up components in the input units.
    """
    lat, lon = origin.latitude_rad, origin.longitude_rad
    slat, clat = math.sin(lat), math.cos(lat)
    slon, clon = math.sin(lon), math.cos(lon)
    x, y, z = vector.x, vector.y, vector.z
    return Vector3(
        -slon * x + clon * y,
        -slat * clon * x - slat * slon * y + clat * z,
        clat * clon * x + clat * slon * y + slat * z,
    )


def enu_vector_to_ecef(vector: Vector3, origin: GeoPoint) -> Vector3:
    """! @brief Rotate a local ENU vector into ECEF axes.

    @param vector Vector with east, north and up components.
    @param origin Geographic point defining the local tangent axes.
    @return Earth-fixed vector in the input units.
    """
    lat, lon = origin.latitude_rad, origin.longitude_rad
    slat, clat = math.sin(lat), math.cos(lat)
    slon, clon = math.sin(lon), math.cos(lon)
    e, n, u = vector.x, vector.y, vector.z
    return Vector3(
        -slon * e - slat * clon * n + clat * clon * u,
        clon * e - slat * slon * n + clat * slon * u,
        clat * n + slat * u,
    )


def enu_to_ned(vector: Vector3) -> Vector3:
    """! @brief Convert ENU to NED or NED to ENU.

    @param vector Vector in ENU or NED component order.
    @return Vector in the opposite convention with the vertical component negated.
    """
    return Vector3(vector.y, vector.x, -vector.z)


def ecef_to_geodetic(vector: Vector3) -> GeoPoint:
    """! @brief Convert terrestrial ECEF meters to WGS84 ellipsoidal coordinates.

    @param vector Earth-centered, Earth-fixed position in meters.
    @return WGS84 latitude and longitude in radians and ellipsoidal altitude in meters.
    """
    x, y, z = vector.x, vector.y, vector.z
    p = math.hypot(x, y)
    b = WGS84_A_M * math.sqrt(1 - WGS84_E2)
    if math.hypot(p, z) < b / 2:
        raise ValueError("ECEF point is too close to Earth's center")
    if p < 1e-8:
        return GeoPoint(math.copysign(math.pi / 2, z), 0, abs(z) - b, AltitudeReference.ELLIPSOID)
    lat = math.atan2(z, p * (1 - WGS84_E2))
    for _ in range(20):
        n = WGS84_A_M / math.sqrt(1 - WGS84_E2 * math.sin(lat) ** 2)
        next_lat = math.atan2(z + WGS84_E2 * n * math.sin(lat), p)
        if abs(next_lat - lat) < 1e-13:
            lat = next_lat
            break
        lat = next_lat
    else:
        raise ValueError("Geodetic conversion did not converge")
    h = (
        p * math.cos(lat)
        + z * math.sin(lat)
        - WGS84_A_M * math.sqrt(1 - WGS84_E2 * math.sin(lat) ** 2)
    )
    return GeoPoint(lat, math.atan2(y, x), h, AltitudeReference.ELLIPSOID)


def transform_vector(
    vector: Vector3,
    source: ReferenceFrame,
    target: ReferenceFrame,
    origin: GeoPoint,
    *,
    orientation: Quaternion | None = None,
    orientation_frame: ReferenceFrame = ReferenceFrame.NED,
) -> Vector3:
    """! @brief Rotate vectors between Earth-fixed, local and body axes at one origin.

    @param vector Vector expressed in the source axes.
    @param source Frame of the supplied vector.
    @param target Frame for the result.
    @param origin Geographic point defining the local tangent axes.
    @param orientation Active rotation from body axes to orientation_frame, required for conversion
        involving body axes.
    @param orientation_frame Non-body frame to which the body orientation maps.
    @return Vector expressed in the target axes with its units preserved.
    """
    if source == target:
        return vector
    if orientation_frame == ReferenceFrame.BODY:
        raise ValueError("Invalid orientation frame")
    if source == ReferenceFrame.BODY:
        if orientation is None:
            raise ValueError("Body orientation is required")
        vector = Vector3(*orientation.rotate(vector.x, vector.y, vector.z))
        source = orientation_frame
    if target == ReferenceFrame.BODY:
        if orientation is None:
            raise ValueError("Body orientation is required")
        local = transform_vector(vector, source, orientation_frame, origin)
        return Vector3(*orientation.conjugate().rotate(local.x, local.y, local.z))
    if source == target:
        return vector
    if source == ReferenceFrame.ECEF:
        vector = ecef_vector_to_enu(vector, origin)
    elif source == ReferenceFrame.NED:
        vector = enu_to_ned(vector)
    if target == ReferenceFrame.ECEF:
        return enu_vector_to_ecef(vector, origin)
    if target == ReferenceFrame.NED:
        return enu_to_ned(vector)
    return vector
