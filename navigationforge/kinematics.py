"""! @brief Generic frame-aware motion contracts."""

import math
from dataclasses import dataclass
from enum import Enum

from navigationforge.geospatial import GeoPoint
from navigationforge.orientation import Quaternion


class ReferenceFrame(Enum):
    """! @brief Coordinate axes for vector components."""

    ECEF = "ecef"
    ENU = "enu"
    NED = "ned"
    BODY = "body"


class Provenance(Enum):
    """! @brief Origin of a state estimate."""

    MEASURED = "measured"
    ESTIMATED = "estimated"
    INTERPOLATED = "interpolated"
    PREDICTED = "predicted"


@dataclass(frozen=True, slots=True)
class Vector3:
    """! @brief Finite Cartesian vector."""

    x: float
    y: float
    z: float

    def __post_init__(self) -> None:
        """! @brief Reject nonfinite Cartesian components.

        @param self Instance whose fields are validated.
        """
        if not all(math.isfinite(v) for v in (self.x, self.y, self.z)):
            raise ValueError("Vector must be finite")


@dataclass(frozen=True, slots=True)
class MotionSample:
    """! @brief UTC Unix seconds; angular rates and accelerations use body axes."""

    object_id: str
    source_id: str
    timestamp_s: float
    position: GeoPoint
    velocity_m_s: Vector3 | None = None
    acceleration_m_s2: Vector3 | None = None
    frame: ReferenceFrame = ReferenceFrame.NED
    orientation: Quaternion | None = None
    orientation_provenance: Provenance | None = None

    angular_velocity_rad_s: Vector3 | None = None
    angular_acceleration_rad_s2: Vector3 | None = None
    orientation_frame: ReferenceFrame = ReferenceFrame.NED
    position_provenance: Provenance = Provenance.MEASURED
    position_stddev_m: float | None = None

    def __post_init__(self) -> None:
        """! @brief Validate sample identity, timestamp, uncertainty and orientation metadata.

        @param self Instance whose fields are validated.
        """
        if self.position_stddev_m is not None and (
            not math.isfinite(self.position_stddev_m) or self.position_stddev_m < 0
        ):
            raise ValueError("Invalid position uncertainty")
        if self.orientation_frame == ReferenceFrame.BODY:
            raise ValueError("Orientation must map body to a reference frame")
        if not self.object_id or not self.source_id or not math.isfinite(self.timestamp_s):
            raise ValueError("Invalid sample identity or timestamp")
        if (self.orientation is None) != (self.orientation_provenance is None):
            raise ValueError("Orientation and its provenance must be supplied together")
