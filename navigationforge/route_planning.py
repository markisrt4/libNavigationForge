# SPDX-FileCopyrightText: 2026 Mark G. Russell
# SPDX-License-Identifier: MIT

"""Public data types for route planning."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto

from navigationforge.geospatial import GeoPoint as GeoPoint
from navigationforge.route_geometry import RouteGeometry


class RouteTurn(str, Enum):
    """Provider-neutral maneuver direction for visual guidance."""

    UNKNOWN = "unknown"
    STRAIGHT = "straight"
    LEFT = "left"
    RIGHT = "right"
    U_TURN = "u_turn"
    ROUNDABOUT = "roundabout"
    ARRIVE = "arrive"


class TravelMode(Enum):
    """Supported route-planning travel modes."""

    AUTO = auto()
    BICYCLE = auto()
    PEDESTRIAN = auto()
    MOTORCYCLE = auto()


@dataclass(frozen=True, slots=True)
class RouteRequest:
    """Request for a route between two geographic locations."""

    origin: GeoPoint
    destination: GeoPoint
    travel_mode: TravelMode = TravelMode.AUTO


@dataclass(frozen=True, slots=True)
class RouteManeuver:
    """One maneuver in a calculated route."""

    instruction: str
    verbal_instruction: str | None

    distance_m: float
    duration_s: float

    begin_shape_index: int
    end_shape_index: int
    turn: RouteTurn = RouteTurn.UNKNOWN
    road_name: str | None = None


@dataclass(frozen=True, slots=True)
class RouteResult:
    """Calculated route returned by a route-planning controller."""

    distance_m: float
    duration_s: float

    shape: tuple[GeoPoint, ...]
    maneuvers: tuple[RouteManeuver, ...]
    operation_id: str | None = None

    def geometry(self) -> RouteGeometry:
        """Build the provider-independent geometry used by guidance and playback."""
        return RouteGeometry(self.shape, self.duration_s)
