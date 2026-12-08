# SPDX-FileCopyrightText: 2026 Mark G. Russell
# SPDX-License-Identifier: MIT

"""! @brief Convert Valhalla wire requests and responses to and from SI routes."""

from __future__ import annotations

from dataclasses import replace
from math import degrees
from typing import Any

from navigationforge.route_planning import (
    GeoPoint,
    RouteManeuver,
    RouteRequest,
    RouteResult,
    RouteTurn,
    TravelMode,
)


class ValhallaRouteCodec:
    """! @brief Translate the Valhalla REST payload without opening a connection."""

    @staticmethod
    def encode_request(
        request: RouteRequest,
    ) -> dict[str, Any]:
        """! @brief Encode a route request for the REST API.

        @param request Origin, destination and travel mode in the library's SI representation.
        @return REST request with coordinates in degrees and distance units set to miles.
        """
        return {
            "locations": [
                {
                    "lat": degrees(request.origin.latitude_rad),
                    "lon": degrees(request.origin.longitude_rad),
                    "type": "break",
                },
                {
                    "lat": degrees(request.destination.latitude_rad),
                    "lon": degrees(request.destination.longitude_rad),
                    "type": "break",
                },
            ],
            "costing": (ValhallaRouteCodec._costing_name(request.travel_mode)),
            "units": "miles",
            "language": "en-US",
        }

    @staticmethod
    def _costing_name(
        travel_mode: TravelMode,
    ) -> str:
        costing_names = {
            TravelMode.AUTO: "auto",
            TravelMode.BICYCLE: "bicycle",
            TravelMode.PEDESTRIAN: "pedestrian",
            TravelMode.MOTORCYCLE: "motorcycle",
        }

        return costing_names[travel_mode]

    @classmethod
    def decode_route(
        cls,
        response: dict[str, Any],
    ) -> RouteResult:
        """! @brief Decode route geometry and maneuvers, converting wire distances to meters.

        @param cls Class receiving the call.
        @param response Valhalla payload with trip summary and legs and distances in miles.
        @return Route with shape coordinates in radians, distances in meters and durations in
            seconds.
        """
        trip = response.get("trip")

        if not isinstance(trip, dict):
            raise ValueError("Valhalla response does not contain a trip")

        summary = trip.get("summary")

        if not isinstance(summary, dict):
            raise ValueError("Valhalla trip does not contain a summary")

        legs = trip.get("legs")

        if not isinstance(legs, list) or not legs:
            raise ValueError("Valhalla trip does not contain route legs")

        route_shape: list[GeoPoint] = []
        route_maneuvers: list[RouteManeuver] = []

        for leg in legs:
            if not isinstance(leg, dict):
                continue

            shape_offset = cls._append_leg_shape(route_shape, leg)
            if shape_offset is not None:
                cls._append_leg_maneuvers(route_maneuvers, leg, shape_offset)

        return RouteResult(
            distance_m=float(summary.get("length", 0.0)) * 1609.344,
            duration_s=float(summary.get("time", 0.0)),
            shape=tuple(route_shape),
            maneuvers=tuple(route_maneuvers),
        )

    @classmethod
    def _append_leg_shape(
        cls,
        route_shape: list[GeoPoint],
        leg: dict[str, Any],
    ) -> int | None:
        encoded_shape = leg.get("shape")
        if not isinstance(encoded_shape, str) or not encoded_shape:
            return None

        leg_shape = cls._decode_polyline6(encoded_shape)
        offset = len(route_shape)
        if route_shape and route_shape[-1] == leg_shape[0]:
            offset -= 1
            leg_shape = leg_shape[1:]
        route_shape.extend(leg_shape)
        return offset

    @classmethod
    def _append_leg_maneuvers(
        cls,
        route_maneuvers: list[RouteManeuver],
        leg: dict[str, Any],
        shape_offset: int,
    ) -> None:
        maneuvers = leg.get("maneuvers")

        if not isinstance(maneuvers, list):
            return

        for maneuver in maneuvers:
            parsed = cls._parse_maneuver(maneuver)

            if parsed is not None:
                route_maneuvers.append(
                    replace(
                        parsed,
                        begin_shape_index=parsed.begin_shape_index + shape_offset,
                        end_shape_index=parsed.end_shape_index + shape_offset,
                    )
                )

    @staticmethod
    def _parse_maneuver(
        maneuver: object,
    ) -> RouteManeuver | None:
        if not isinstance(maneuver, dict):
            return None

        instruction = maneuver.get("instruction")

        if not isinstance(instruction, str):
            return None

        verbal_instruction = maneuver.get("verbal_pre_transition_instruction")

        if not isinstance(
            verbal_instruction,
            str,
        ):
            verbal_instruction = None

        # Valhalla's numeric maneuver types are confined to this provider adapter.
        turn_type = maneuver.get("type")
        directions = {
            **dict.fromkeys((1, 2, 3, 7, 8, 17, 22, 25), RouteTurn.STRAIGHT),
            **dict.fromkeys((9, 10, 11, 18, 20, 23), RouteTurn.RIGHT),
            **dict.fromkeys((14, 15, 16, 19, 21, 24), RouteTurn.LEFT),
            **dict.fromkeys((12, 13), RouteTurn.U_TURN),
            **dict.fromkeys((26, 27), RouteTurn.ROUNDABOUT),
            **dict.fromkeys((4, 5, 6), RouteTurn.ARRIVE),
        }
        turn = (
            directions.get(turn_type, RouteTurn.UNKNOWN)
            if isinstance(turn_type, int) and not isinstance(turn_type, bool)
            else RouteTurn.UNKNOWN
        )
        names = maneuver.get("street_names", [])
        road_name = (
            next((name for name in names if isinstance(name, str) and name.strip()), None)
            if isinstance(names, list)
            else None
        )
        return RouteManeuver(
            turn=turn,
            road_name=road_name,
            instruction=instruction,
            verbal_instruction=verbal_instruction,
            distance_m=float(maneuver.get("length", 0.0)) * 1609.344,
            duration_s=float(maneuver.get("time", 0.0)),
            begin_shape_index=int(
                maneuver.get(
                    "begin_shape_index",
                    0,
                )
            ),
            end_shape_index=int(
                maneuver.get(
                    "end_shape_index",
                    0,
                )
            ),
        )

    @classmethod
    def _decode_polyline6(
        cls,
        encoded: str,
    ) -> list[GeoPoint]:
        """Decode a Valhalla six-digit encoded polyline."""

        points: list[GeoPoint] = []

        latitude = 0
        longitude = 0
        index = 0

        while index < len(encoded):
            latitude_delta, index = cls._decode_polyline_value(
                encoded,
                index,
            )

            longitude_delta, index = cls._decode_polyline_value(
                encoded,
                index,
            )

            latitude += latitude_delta
            longitude += longitude_delta

            points.append(
                GeoPoint.from_degrees(
                    latitude_deg=(latitude / 1_000_000.0),
                    longitude_deg=(longitude / 1_000_000.0),
                )
            )

        return points

    @staticmethod
    def _decode_polyline_value(
        encoded: str,
        index: int,
    ) -> tuple[int, int]:
        result = 0
        shift = 0

        while True:
            if index >= len(encoded):
                raise ValueError("Invalid Valhalla encoded polyline")

            value = ord(encoded[index]) - 63
            index += 1

            result |= (value & 0x1F) << shift

            shift += 5

            if value < 0x20:
                break

        if result & 1:
            delta = ~(result >> 1)
        else:
            delta = result >> 1

        return delta, index
