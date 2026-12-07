"""Renderer-independent geographic camera poses in SI units."""

from dataclasses import dataclass, replace
from math import atan2, cos, expm1, hypot, isfinite, pi, sin

from navigationforge.geospatial import GeoPoint, destination, interpolate_position
from navigationforge.kinematics import Vector3
from navigationforge.orientation import Quaternion

_ZERO_OFFSET = Vector3(0, 0, 0)
_FORWARD_LOOK = Quaternion(1, 0, 0, 0)


@dataclass(frozen=True, slots=True)
class CameraPose:
    """Camera position and active forward/right/down to local NED rotation."""

    position: GeoPoint
    orientation: Quaternion

    def interpolate(self, target: "CameraPose", fraction: float) -> "CameraPose":
        """Interpolate position and shortest-arc orientation."""
        return CameraPose(
            interpolate_position(self.position, target.position, fraction),
            self.orientation.slerp(target.orientation, fraction),
        )

    def smooth(self, target: "CameraPose", elapsed_s: float, response_s: float) -> "CameraPose":
        """Apply an exponential response with a configurable time constant."""
        if not isfinite(elapsed_s) or elapsed_s < 0 or not isfinite(response_s) or response_s <= 0:
            raise ValueError("Invalid camera response or elapsed time")
        return self.interpolate(target, -expm1(-elapsed_s / response_s))


def _offset(position: GeoPoint, ned_m: Vector3) -> GeoPoint:
    if ned_m.z and position.altitude_m is None:
        raise ValueError("A vertical camera offset requires target altitude")
    point = position
    if ned_m.x or ned_m.y:
        point = destination(position, atan2(ned_m.y, ned_m.x), hypot(ned_m.x, ned_m.y))
    if position.altitude_m is not None:
        point = replace(point, altitude_m=position.altitude_m - ned_m.z)
    return point


def cockpit_pose(
    position: GeoPoint,
    attitude: Quaternion,
    *,
    offset_m: Vector3 = _ZERO_OFFSET,
    look: Quaternion = _FORWARD_LOOK,
) -> CameraPose:
    """Place a camera at a body-relative offset and compose a local free-look rotation."""
    return CameraPose(
        _offset(position, Vector3(*attitude.rotate(offset_m.x, offset_m.y, offset_m.z))),
        attitude.compose(look),
    )


def orbit_pose(
    target: GeoPoint,
    *,
    azimuth_rad: float,
    elevation_rad: float,
    range_m: float,
) -> CameraPose:
    """Place the eye on a spherical orbit and aim it back at the target."""
    if not isfinite(range_m) or range_m <= 0 or not -pi / 2 <= elevation_rad <= pi / 2:
        raise ValueError("Invalid camera orbit")
    horizontal_m = range_m * cos(elevation_rad)
    point = _offset(
        target,
        Vector3(
            horizontal_m * cos(azimuth_rad),
            horizontal_m * sin(azimuth_rad),
            -range_m * sin(elevation_rad),
        ),
    )
    return CameraPose(point, Quaternion.from_euler(0, -elevation_rad, azimuth_rad + pi))


def chase_pose(
    target: GeoPoint,
    course_rad: float,
    *,
    range_m: float = 180.0,
    elevation_rad: float = 0.22,
) -> CameraPose:
    """Aim at the target from behind its course and above its position."""
    return orbit_pose(
        target, azimuth_rad=course_rad + pi, elevation_rad=elevation_rad, range_m=range_m
    )
