"""Geographic camera contracts."""

import math

import pytest

from navigationforge.camera import chase_pose, cockpit_pose, orbit_pose
from navigationforge.geospatial import AltitudeReference, GeoPoint, distance_m
from navigationforge.kinematics import Vector3
from navigationforge.orientation import Quaternion


def test_chase_geometry() -> None:
    target = GeoPoint(0, 0, 1500, AltitudeReference.ELLIPSOID)
    pose = chase_pose(target, math.pi / 2, range_m=250, elevation_rad=0.3)
    assert pose.position.longitude_rad < 0
    assert distance_m(target, pose.position) == pytest.approx(250 * math.cos(0.3))
    assert pose.position.altitude_m == pytest.approx(1500 + 250 * math.sin(0.3))
    assert pose.position.altitude_reference is AltitudeReference.ELLIPSOID
    assert pose.orientation.to_euler() == pytest.approx((0, -0.3, math.pi / 2))


def test_cockpit_offsets_and_smoothing() -> None:
    target = GeoPoint(0, 0, 1500)
    attitude = Quaternion.from_euler(0, 0, math.pi / 2)
    look = Quaternion.from_euler(0, 0, math.pi / 4)
    cockpit = cockpit_pose(target, attitude, offset_m=Vector3(10, 0, -2), look=look)
    assert cockpit.position.longitude_rad > 0
    assert cockpit.position.altitude_m == 1502
    assert cockpit.orientation.to_euler()[2] == pytest.approx(3 * math.pi / 4)
    orbit = orbit_pose(target, azimuth_rad=0, elevation_rad=0, range_m=10)
    assert cockpit.smooth(orbit, 0, 1) == cockpit
    blended = cockpit.smooth(orbit, math.log(2), 1)
    assert blended.position.altitude_m == pytest.approx(1501)
