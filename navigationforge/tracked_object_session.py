# SPDX-License-Identifier: MIT
"""! @brief Selected-target sessions over normalized motion observations."""

import math
from collections.abc import Callable

from navigationforge.kinematics import MotionSample
from navigationforge.tracking import ObjectTrack, TrackEstimate


class TrackedObjectSession:
    """! @brief Track one selected object using a caller-supplied consistent timebase."""

    def __init__(
        self,
        *,
        estimate_attitude: Callable[[MotionSample, MotionSample], MotionSample] | None = None,
    ) -> None:
        """! @brief Create a session with no selected object.

        @param self Instance receiving the call.
        @param estimate_attitude Optional callback that receives the previous and new samples and
            returns the observation to retain.
        """
        self._estimate_attitude = estimate_attitude
        self._identity: tuple[str, str] | None = None
        self._track = ObjectTrack()

    def select(self, source_id: str, object_id: str) -> None:
        """! @brief Select a target and discard history belonging to another object.

        @param self Instance receiving the call.
        @param source_id Identifier of the selected telemetry source.
        @param object_id Identifier of the object within that source.
        """
        identity = (source_id, object_id)
        if identity != self._identity:
            self._track = ObjectTrack()
            self._identity = identity

    def stop(self) -> None:
        """! @brief Release the selected target and its history.

        @param self Instance receiving the call.
        """
        self._identity = None
        self._track = ObjectTrack()

    def update(self, sample: MotionSample) -> bool:
        """! @brief Accept newer observations for the selected target only.

        @param self Instance receiving the call.
        @param sample Observation with source, object and sample time.
        @return True if the observation was retained.
        """
        if (sample.source_id, sample.object_id) != self._identity:
            return False
        history = self._track.history
        if history:
            previous = history[-1]
            elapsed = sample.timestamp_s - previous.timestamp_s
            if elapsed <= 0:
                return False
            if elapsed <= 10 and self._estimate_attitude is not None:
                sample = self._estimate_attitude(previous, sample)
        return self._track.update(sample)

    def pose(self, now_s: float) -> TrackEstimate | None:
        """! @brief Return a fresh bounded prediction, or no usable camera target.

        @param self Instance receiving the call.
        @param now_s Finite query time in UTC Unix seconds on the observation timebase.
        @return Fresh estimate or None when history is empty, stale or newer than the query.
        """
        if not math.isfinite(now_s):
            raise ValueError("Invalid tracking time")
        history = self._track.history
        if not history or now_s < history[-1].timestamp_s:
            return None
        estimate = self._track.estimate(now_s)
        return estimate if estimate is not None and not estimate.stale else None
