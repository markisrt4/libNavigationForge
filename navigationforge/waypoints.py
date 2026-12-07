"""Generic direct-to waypoint navigation."""

from dataclasses import dataclass

from navigationforge.geospatial import GeoPoint, distance_m, initial_bearing_rad


@dataclass(frozen=True, slots=True)
class DirectTo:
    """Surface distance and initial true course to a waypoint."""

    distance_m: float
    course_rad: float | None


def direct_to(position: GeoPoint, waypoint: GeoPoint) -> DirectTo:
    """Compute direct-to geometry; undefined course remains absent."""
    distance = distance_m(position, waypoint)
    try:
        course = initial_bearing_rad(position, waypoint)
    except ValueError:
        course = None
    return DirectTo(distance, course)
