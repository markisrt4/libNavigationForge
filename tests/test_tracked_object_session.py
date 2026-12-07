# SPDX-License-Identifier: MIT
"""Hardware-free flight session regression tests."""

from navigationforge.aviation import estimate_from_samples
from navigationforge.geospatial import GeoPoint
from navigationforge.kinematics import MotionSample, Provenance, Vector3
from navigationforge.tracked_object_session import TrackedObjectSession


def sample(timestamp: float, object_id: str = "aircraft") -> MotionSample:
    """Build an observation on a synthetic shared clock."""
    return MotionSample(
        object_id, "simulation", timestamp, GeoPoint(0, 0, 100), Vector3(100, 0, -2)
    )


def test_session_lifecycle() -> None:
    session = TrackedObjectSession(estimate_attitude=estimate_from_samples)
    assert not session.update(sample(1))
    session.select("simulation", "aircraft")
    assert session.update(sample(1))
    assert not session.update(sample(1))
    assert not session.update(sample(2, "other"))
    assert session.update(sample(2))
    pose = session.pose(3)
    assert pose is not None and pose.predicted
    assert pose.sample.orientation is not None
    assert pose.sample.orientation_provenance == Provenance.PREDICTED
    assert session.pose(13) is None
    session.stop()
    assert session.pose(3) is None


def test_switch_target() -> None:
    session = TrackedObjectSession(estimate_attitude=estimate_from_samples)
    session.select("simulation", "aircraft")
    assert session.update(sample(1))
    session.select("simulation", "other")
    assert session.pose(2) is None
    assert session.update(sample(2, "other"))
