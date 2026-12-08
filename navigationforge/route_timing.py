"""! @brief Estimated route traversal time from provider maneuver durations."""

import math
from bisect import bisect_left

from navigationforge.route_geometry import RouteGeometry
from navigationforge.route_planning import RouteManeuver


class RouteTiming:
    """! @brief Map path progress in meters to nominal elapsed and remaining seconds."""

    def __init__(self, geometry: RouteGeometry, maneuvers: tuple[RouteManeuver, ...]) -> None:
        """! @brief Build a timing profile, falling back to uniform speed when maneuver timings are
            unusable.

        @param self Instance receiving the call.
        @param geometry Path geometry and total nominal duration.
        @param maneuvers Ordered maneuver intervals and provider durations.
        """
        self._distances = geometry.cumulative_distances_m
        self._duration_s = geometry.duration_s
        times = self._maneuver_times(maneuvers)
        if times is None:
            times = tuple(
                geometry.duration_s * distance / geometry.length_m for distance in self._distances
            )
        self._times = times

    def _maneuver_times(self, maneuvers: tuple[RouteManeuver, ...]) -> tuple[float, ...] | None:
        distances = self._distances
        times = [0.0] * len(distances)
        end = 0
        elapsed_s = 0.0
        for maneuver in maneuvers:
            begin, finish = maneuver.begin_shape_index, maneuver.end_shape_index
            if (
                begin != end
                or not begin <= finish < len(distances)
                or not math.isfinite(maneuver.duration_s)
                or maneuver.duration_s < 0
            ):
                return None
            length = distances[finish] - distances[begin]
            for index in range(begin, finish + 1):
                ratio = (distances[index] - distances[begin]) / length if length else 0
                times[index] = elapsed_s + ratio * maneuver.duration_s
            elapsed_s += maneuver.duration_s
            end = finish
        if end != len(distances) - 1 or elapsed_s <= 0:
            return None
        return tuple(value * self._duration_s / elapsed_s for value in times)

    def elapsed_s(self, progress_m: float) -> float:
        """! @brief Estimate elapsed duration at clamped route progress.

        @param self Instance receiving the call.
        @param progress_m Finite distance along the route in meters.
        @return Nominal seconds since the route start.
        """
        if not math.isfinite(progress_m):
            raise ValueError("Invalid progress")
        if progress_m <= 0:
            return 0.0
        if progress_m >= self._distances[-1]:
            return self._duration_s
        index = bisect_left(self._distances, progress_m, lo=1)
        start = self._distances[index - 1]
        ratio = (progress_m - start) / (self._distances[index] - start)
        return self._times[index - 1] + ratio * (self._times[index] - self._times[index - 1])

    def remaining_s(self, progress_m: float) -> float:
        """! @brief Estimate time to arrival from clamped route progress.

        @param self Instance receiving the call.
        @param progress_m Finite distance along the route in meters.
        @return Nominal seconds until the route ends.
        """
        return self._duration_s - self.elapsed_s(progress_m)
