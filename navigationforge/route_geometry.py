"""! @brief Provider-independent geographic route geometry in SI units."""

import math
from dataclasses import dataclass, field
from itertools import accumulate, pairwise

from navigationforge.geospatial import (
    EARTH_RADIUS_M,
    GeoPoint,
    destination,
    distance_m,
    initial_bearing_rad,
    interpolate_position,
)


@dataclass(frozen=True, slots=True)
class RouteProjection:
    """! @brief Surface distances from a position to a route and along the route."""

    distance_along_route_m: float
    distance_from_route_m: float


@dataclass(frozen=True, slots=True)
class RouteGeometry:
    """! @brief Ordered geographic path and nominal traversal duration."""

    shape: tuple[GeoPoint, ...]
    duration_s: float
    cumulative_distances_m: tuple[float, ...] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        """! @brief Validate the shape and duration and compute cumulative spherical distances.

        @param self Instance receiving the call.
        """
        if len(self.shape) < 2 or not math.isfinite(self.duration_s) or self.duration_s < 0:
            raise ValueError("Invalid route geometry")
        distances = (distance_m(a, b) for a, b in pairwise(self.shape))
        object.__setattr__(
            self, "cumulative_distances_m", tuple(accumulate(distances, initial=0.0))
        )
        if self.length_m <= 0:
            raise ValueError("Route must have nonzero length")

    @property
    def length_m(self) -> float:
        """! @brief Return total spherical path length.

        @param self Instance receiving the call.
        @return Total spherical distance along the shape in meters.
        """
        return self.cumulative_distances_m[-1]

    def position_at(self, progress_m: float) -> tuple[GeoPoint, float]:
        """! @brief Return geographic position and true course at clamped path progress.

        @param self Instance receiving the call.
        @param progress_m Finite distance from the route start in meters, clamped to the path.
        @return Geographic position and true course in radians.
        """
        if not math.isfinite(progress_m):
            raise ValueError("Invalid progress")
        remaining = max(0.0, progress_m)
        last = None
        for a, b in pairwise(self.shape):
            length = distance_m(a, b)
            if length < 1e-8:
                continue
            arrival_course_rad = (initial_bearing_rad(b, a) + math.pi) % math.tau
            last = (b, arrival_course_rad)
            if remaining <= length:
                point = interpolate_position(a, b, remaining / length)
                course_rad = (
                    arrival_course_rad
                    if length - remaining < 1e-8
                    else initial_bearing_rad(point, b)
                )
                return point, course_rad
            remaining -= length
        if last is None:
            raise ValueError("No traversable segment")
        return last

    def project(self, position: GeoPoint) -> RouteProjection:
        """! @brief Find the closest point on the spherical route, preferring earlier ties.

        @param self Instance receiving the call.
        @param position Geographic point to project onto the path.
        @return Distance along the route and distance from it, both in meters.
        """
        best = RouteProjection(0.0, distance_m(self.shape[0], position))
        for index, (start, end) in enumerate(pairwise(self.shape)):
            begin_m = self.cumulative_distances_m[index]
            end_m = self.cumulative_distances_m[index + 1]
            segment_m = end_m - begin_m
            offset_m = _segment_projection_m(start, end, position, segment_m)
            if 0 < offset_m < segment_m:
                nearest = destination(start, initial_bearing_rad(start, end), offset_m)
            else:
                nearest = end if offset_m == segment_m else start
            distance = distance_m(nearest, position)
            if distance < best.distance_from_route_m:
                best = RouteProjection(begin_m + offset_m, distance)
        return best


def _segment_projection_m(
    start: GeoPoint, end: GeoPoint, position: GeoPoint, segment_m: float
) -> float:
    """Project onto the minor great-circle arc, with endpoints as fallback."""
    start_distance_m = distance_m(start, position)
    if segment_m == 0 or start_distance_m == 0:
        return 0.0
    try:
        bearing_delta = initial_bearing_rad(start, position) - initial_bearing_rad(start, end)
    except ValueError:
        # Coincident and antipodal pairs have no unique bearing.
        pass
    else:
        arc = start_distance_m / EARTH_RADIUS_M
        offset_m = EARTH_RADIUS_M * math.atan2(
            math.sin(arc) * math.cos(bearing_delta), math.cos(arc)
        )
        if 0 < offset_m < segment_m:
            return offset_m
    return segment_m if distance_m(end, position) < start_distance_m else 0.0
