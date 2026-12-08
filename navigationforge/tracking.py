"""! @brief Source-independent bounded motion tracking."""

import math
from collections import deque
from dataclasses import dataclass, replace

from navigationforge.angular_motion import integrate_orientation
from navigationforge.geospatial import destination
from navigationforge.interpolation import interpolate_samples
from navigationforge.kinematics import MotionSample, Provenance, ReferenceFrame, Vector3


@dataclass(frozen=True, slots=True)
class TrackEstimate:
    """! @brief A sample and its prediction/freshness metadata."""

    sample: MotionSample
    age_s: float
    predicted: bool
    stale: bool


class ObjectTrack:
    """! @brief Bounded history for one object and one telemetry source."""

    def __init__(
        self, *, capacity: int = 120, stale_after_s: float = 10.0, prediction_limit_s: float = 3.0
    ) -> None:
        """! @brief Configure bounded observation history and prediction.

        @param self Instance receiving the call.
        @param capacity Maximum retained observations, at least two.
        @param stale_after_s Nonnegative age in seconds above which an observation is stale.
        @param prediction_limit_s Maximum prediction interval in seconds, at most the stale age or
            60 seconds.
        """
        if (
            capacity < 2
            or not all(math.isfinite(v) and v >= 0 for v in (stale_after_s, prediction_limit_s))
            or prediction_limit_s > min(stale_after_s, 60.0)
        ):
            raise ValueError("Invalid tracking limits")
        self._history: deque[MotionSample] = deque(maxlen=capacity)
        self._stale_after = stale_after_s
        self._prediction_limit = prediction_limit_s

    @property
    def history(self) -> tuple[MotionSample, ...]:
        """! @brief Return immutable chronological observations.

        @param self Instance receiving the call.
        @return Retained observations ordered from oldest to newest.
        """
        return tuple(self._history)

    def update(self, sample: MotionSample) -> bool:
        """! @brief Accept strictly newer observations; reject duplicates and late data.

        @param self Instance receiving the call.
        @param sample Observation matching the source and object of any retained history.
        @return True if the sample was appended, or False if its time is duplicate or late.
        """
        if self._history:
            previous = self._history[-1]
            if (sample.object_id, sample.source_id) != (previous.object_id, previous.source_id):
                raise ValueError("Track identity mismatch")
            if sample.timestamp_s <= previous.timestamp_s:
                return False
        self._history.append(sample)
        return True

    def sample_at(self, timestamp_s: float) -> MotionSample | None:
        """! @brief Interpolate retained history without extrapolating.

        @param self Instance receiving the call.
        @param timestamp_s Finite query time in UTC Unix seconds.
        @return Exact or interpolated sample within the retained time span, or None outside it.
        """
        if not math.isfinite(timestamp_s):
            raise ValueError("Invalid query time")
        for sample in self._history:
            if sample.timestamp_s == timestamp_s:
                return sample
        for first, second in zip(self.history, self.history[1:], strict=False):
            if first.timestamp_s < timestamp_s < second.timestamp_s:
                return interpolate_samples(first, second, timestamp_s)
        return None

    def estimate(self, now_s: float) -> TrackEstimate | None:
        """! @brief Estimate motion from the latest observation within the configured prediction
            interval.

        @param self Instance receiving the call.
        @param now_s Finite query time in UTC Unix seconds at or after the latest observation.
        @return Estimate with freshness metadata, or None if no observation is retained.
        """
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
        acceleration = sample.acceleration_m_s2
        an = ae = au = 0.0
        if acceleration is not None:
            if sample.frame == ReferenceFrame.NED:
                an, ae, au = acceleration.x, acceleration.y, -acceleration.z
            else:
                an, ae, au = acceleration.y, acceleration.x, acceleration.z
        dn, de = north * dt + an * dt**2 / 2, east * dt + ae * dt**2 / 2
        point = destination(sample.position, math.atan2(de, dn), math.hypot(dn, de))
        if point.altitude_m is not None:
            point = replace(point, altitude_m=point.altitude_m + up * dt + au * dt**2 / 2)
        velocity_next = velocity
        if acceleration is not None:
            velocity_next = Vector3(
                velocity.x + acceleration.x * dt,
                velocity.y + acceleration.y * dt,
                velocity.z + acceleration.z * dt,
            )
        predicted = replace(
            sample,
            position=point,
            timestamp_s=sample.timestamp_s + dt,
            velocity_m_s=velocity_next,
            position_provenance=Provenance.PREDICTED,
            position_stddev_m=None,
            orientation=(
                integrate_orientation(
                    sample.orientation,
                    sample.angular_velocity_rad_s,
                    dt,
                    sample.angular_acceleration_rad_s2,
                )
                if sample.orientation is not None and sample.angular_velocity_rad_s is not None
                else sample.orientation
            ),
            orientation_provenance=(
                Provenance.PREDICTED if sample.orientation is not None else None
            ),
        )
        return TrackEstimate(predicted, age, True, False)


class ObjectTracker:
    """! @brief Manage a bounded collection of independent source/object tracks."""

    def __init__(self, *, max_tracks: int = 1024) -> None:
        """! @brief Create an empty collection of tracks with a fixed capacity.

        @param self Instance receiving the call.
        @param max_tracks Positive maximum number of distinct source and object pairs.
        """
        if max_tracks < 1:
            raise ValueError("Invalid track capacity")
        self._max_tracks = max_tracks
        self._tracks: dict[tuple[str, str], ObjectTrack] = {}

    def update(self, sample: MotionSample) -> bool:
        """! @brief Update a track without silently merging different sources.

        @param self Instance receiving the call.
        @param sample Observation whose source and object identifiers determine the track.
        @return True if the observation was retained, or False if its time is duplicate or late.
        """
        key = (sample.source_id, sample.object_id)
        if key not in self._tracks:
            if len(self._tracks) >= self._max_tracks:
                raise OverflowError("Track capacity reached")
            self._tracks[key] = ObjectTrack()
        return self._tracks[key].update(sample)

    def estimates(self, now_s: float) -> tuple[TrackEstimate, ...]:
        """! @brief Return estimates for all retained tracks.

        @param self Instance receiving the call.
        @param now_s Finite query time in UTC Unix seconds at or after all latest observations.
        @return One estimate per retained track, including estimates marked stale.
        """
        return tuple(
            estimate
            for track in self._tracks.values()
            if (estimate := track.estimate(now_s)) is not None
        )

    def expire(self, now_s: float, *, max_age_s: float = 60.0) -> int:
        """! @brief Remove tracks whose latest observation exceeds the retention age.

        @param self Instance receiving the call.
        @param now_s Finite reference time in UTC Unix seconds.
        @param max_age_s Finite nonnegative maximum age in seconds before removal.
        @return Number of tracks removed.
        """
        if not math.isfinite(now_s) or not math.isfinite(max_age_s) or max_age_s < 0:
            raise ValueError("Invalid expiration time")
        keys = [
            key
            for key, track in self._tracks.items()
            if now_s - track.history[-1].timestamp_s > max_age_s
        ]
        for key in keys:
            del self._tracks[key]
        return len(keys)

    def remove(self, source_id: str, object_id: str) -> None:
        """! @brief Remove an object/source track.

        @param self Instance receiving the call.
        @param source_id Identifier of the track's telemetry source.
        @param object_id Identifier of the track's object within the source.
        """
        self._tracks.pop((source_id, object_id), None)
