"""Source-independent bounded motion tracking."""

import math
from collections import deque
from dataclasses import dataclass, replace

from navigationforge.geospatial import destination
from navigationforge.kinematics import MotionSample, ReferenceFrame


@dataclass(frozen=True, slots=True)
class TrackEstimate:
    """A sample and its prediction/freshness metadata."""

    sample: MotionSample
    age_s: float
    predicted: bool
    stale: bool


class ObjectTrack:
    """Bounded history for one object and one telemetry source."""

    def __init__(self, *, capacity: int = 120, stale_after_s: float = 10.0,
                 prediction_limit_s: float = 3.0) -> None:
        if capacity < 2 or not all(
            math.isfinite(v) and v >= 0 for v in (stale_after_s, prediction_limit_s)
        ) or prediction_limit_s > stale_after_s:
            raise ValueError("Invalid tracking limits")
        self._history: deque[MotionSample] = deque(maxlen=capacity)
        self._stale_after = stale_after_s
        self._prediction_limit = prediction_limit_s

    @property
    def history(self) -> tuple[MotionSample, ...]:
        """Return immutable chronological observations."""
        return tuple(self._history)

    def update(self, sample: MotionSample) -> bool:
        """Accept strictly newer observations; reject duplicates and late data."""
        if self._history:
            previous = self._history[-1]
            if (sample.object_id, sample.source_id) != (previous.object_id, previous.source_id):
                raise ValueError("Track identity mismatch")
            if sample.timestamp_s <= previous.timestamp_s:
                return False
        self._history.append(sample)
        return True

    def estimate(self, now_s: float) -> TrackEstimate | None:
        """Predict local constant velocity for a bounded duration."""
        if not math.isfinite(now_s):
            raise ValueError("Invalid query time")
        if not self._history:
            return None
        sample = self._history[-1]
        age = now_s - sample.timestamp_s
        if age < 0:
            raise ValueError("Query precedes latest observation")
        stale = age > self._stale_after
        dt = min(age, self._prediction_limit)
        velocity = sample.velocity_m_s
        if stale or dt == 0 or velocity is None:
            return TrackEstimate(sample, age, False, stale)
        if sample.frame == ReferenceFrame.NED:
            north, east, up = velocity.x, velocity.y, -velocity.z
        elif sample.frame == ReferenceFrame.ENU:
            north, east, up = velocity.y, velocity.x, velocity.z
        else:
            return TrackEstimate(sample, age, False, stale)
        point = destination(sample.position, math.atan2(east, north), math.hypot(north, east) * dt)
        if point.altitude_m is not None:
            point = replace(point, altitude_m=point.altitude_m + up * dt)
        predicted = replace(sample, position=point, timestamp_s=sample.timestamp_s + dt)
        return TrackEstimate(predicted, age, True, False)


class ObjectTracker:
    """Manage a bounded collection of independent source/object tracks."""

    def __init__(self, *, max_tracks: int = 1024) -> None:
        if max_tracks < 1:
            raise ValueError("Invalid track capacity")
        self._max_tracks = max_tracks
        self._tracks: dict[tuple[str, str], ObjectTrack] = {}

    def update(self, sample: MotionSample) -> bool:
        """Update a track without silently merging different sources."""
        key = (sample.source_id, sample.object_id)
        if key not in self._tracks:
            if len(self._tracks) >= self._max_tracks:
                raise OverflowError("Track capacity reached")
            self._tracks[key] = ObjectTrack()
        return self._tracks[key].update(sample)

    def estimates(self, now_s: float) -> tuple[TrackEstimate, ...]:
        """Return estimates for all retained tracks."""
        return tuple(
            estimate for track in self._tracks.values()
            if (estimate := track.estimate(now_s)) is not None
        )

    def remove(self, source_id: str, object_id: str) -> None:
        """Remove an object/source track."""
        self._tracks.pop((source_id, object_id), None)
