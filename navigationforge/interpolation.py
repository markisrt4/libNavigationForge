"""Interpolate generic motion observations without inventing missing measurements."""

from dataclasses import replace

from navigationforge.geospatial import destination, distance_m, initial_bearing_rad
from navigationforge.kinematics import MotionSample, Provenance, Vector3


def _vector(a: Vector3 | None, b: Vector3 | None, f: float) -> Vector3 | None:
    if a is None or b is None:
        return None
    return Vector3(a.x + (b.x - a.x) * f, a.y + (b.y - a.y) * f, a.z + (b.z - a.z) * f)


def interpolate_samples(first: MotionSample, second: MotionSample, time_s: float) -> MotionSample:
    """Interpolate two ordered samples from the same object and source."""
    if (first.object_id, first.source_id) != (second.object_id, second.source_id):
        raise ValueError("Sample identity mismatch")
    if (
        not first.timestamp_s < second.timestamp_s
        or not first.timestamp_s <= time_s <= second.timestamp_s
    ):
        raise ValueError("Invalid interpolation interval")
    if time_s == first.timestamp_s:
        return first
    if time_s == second.timestamp_s:
        return second
    f = (time_s - first.timestamp_s) / (second.timestamp_s - first.timestamp_s)
    a, b = first.position, second.position
    distance = distance_m(a, b)
    point = a if distance < 1e-8 else destination(a, initial_bearing_rad(a, b), distance * f)
    altitude = None
    if (
        a.altitude_reference == b.altitude_reference
        and a.altitude_m is not None
        and b.altitude_m is not None
    ):
        altitude = a.altitude_m + (b.altitude_m - a.altitude_m) * f
    point = replace(point, altitude_m=altitude)
    orientation = None
    if (
        first.orientation_frame == second.orientation_frame
        and first.orientation is not None
        and second.orientation is not None
    ):
        orientation = first.orientation.slerp(second.orientation, f)
    same_frame = first.frame == second.frame
    return replace(
        first,
        timestamp_s=time_s,
        position=point,
        position_provenance=Provenance.INTERPOLATED,
        position_stddev_m=None,
        velocity_m_s=_vector(first.velocity_m_s, second.velocity_m_s, f) if same_frame else None,
        acceleration_m_s2=_vector(first.acceleration_m_s2, second.acceleration_m_s2, f)
        if same_frame
        else None,
        angular_velocity_rad_s=None,
        angular_acceleration_rad_s2=None,
        orientation=orientation,
        orientation_provenance=Provenance.INTERPOLATED if orientation is not None else None,
    )
