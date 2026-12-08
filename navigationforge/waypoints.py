"""! @brief Generic direct-to waypoint navigation."""

from dataclasses import dataclass

from navigationforge.geospatial import GeoPoint, distance_m, initial_bearing_rad


@dataclass(frozen=True, slots=True)
class DirectTo:
    """! @brief Surface distance and initial true course to a waypoint."""

    distance_m: float
    course_rad: float | None


def direct_to(position: GeoPoint, waypoint: GeoPoint) -> DirectTo:
    """! @brief Compute direct-to geometry; undefined course remains absent.

    @param position Current geographic position.
    @param waypoint Target geographic position.
    @return Surface distance in meters and initial true course in radians when defined.
    """
    distance = distance_m(position, waypoint)
    try:
        course = initial_bearing_rad(position, waypoint)
    except ValueError:
        course = None
    return DirectTo(distance, course)
