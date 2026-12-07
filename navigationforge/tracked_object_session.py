# SPDX-License-Identifier: MIT
"""Selected-target sessions over normalized motion observations."""

import math
from collections.abc import Callable

from navigationforge.kinematics import MotionSample
from navigationforge.tracking import ObjectTrack, TrackEstimate


class TrackedObjectSession:
    """Track one selected object using a caller-supplied consistent timebase."""

    def __init__(
        self,
        *,
        estimate_attitude: Callable[[MotionSample, MotionSample], MotionSample] | None = None,
    ) -> None:
        self._estimate_attitude = estimate_attitude
        self._identity: tuple[str, str] | None = None
        self._track = ObjectTrack()

    def select(self, source_id: str, object_id: str) -> None:
        """Select a target and discard history belonging to another object."""
        identity = (source_id, object_id)
        if identity != self._identity:
            self._track = ObjectTrack()
            self._identity = identity

    def stop(self) -> None:
        """Release the selected target and its history."""
        self._identity = None
        self._track = ObjectTrack()

    def update(self, sample: MotionSample) -> bool:
        """Accept newer observations for the selected target only."""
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
        """Return a fresh bounded prediction, or no usable camera target."""
        if not math.isfinite(now_s):
            raise ValueError("Invalid tracking time")
        history = self._track.history
        if not history or now_s < history[-1].timestamp_s:
            return None
        estimate = self._track.estimate(now_s)
        return estimate if estimate is not None and not estimate.stale else None
