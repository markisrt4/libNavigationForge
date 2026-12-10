# SPDX-FileCopyrightText: 2026 Mark G. Russell
# SPDX-License-Identifier: MIT

"""! @brief Read mapped legal limits, never inferred routing speeds, from Valhalla."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Protocol

from navigationforge.geospatial import GeoPoint


class ValhallaTraceClient(Protocol):
    """! @brief Operation required for trace map matching."""

    def trace_attributes(self, request: dict[str, Any]) -> dict[str, Any]:
        """! @brief Submit a position trace for map matching.

        @param self Instance receiving the call.
        @param request Encoded Valhalla REST request.
        @return Decoded JSON map-matching response.
        """
        ...


@dataclass(frozen=True, slots=True)
class RoadSpeedLimit:
    """! @brief Posted road speed in meters per second and the mapped road name."""

    speed_mps: float
    road_name: str


def _matched_edge(result: dict[str, Any]) -> dict[str, Any] | None:
    points, edges = result.get("matched_points"), result.get("edges")
    if not isinstance(points, list) or not points or not isinstance(edges, list):
        return None
    point = points[-1]
    if not isinstance(point, dict) or point.get("type") != "matched":
        return None
    index, distance = point.get("edge_index"), point.get("distance_from_trace_point")
    if type(index) is not int or not 0 <= index < len(edges):
        return None
    if (
        not isinstance(distance, (int, float))
        or isinstance(distance, bool)
        or not math.isfinite(distance)
        or not 0 <= distance <= 20
    ):
        return None
    if point.get("begin_route_discontinuity") or point.get("end_route_discontinuity"):
        return None
    edge = edges[index]
    return edge if isinstance(edge, dict) else None


class ValhallaSpeedLimitProvider:
    """! @brief Look up a posted speed limit for the road matched to a location trace."""

    def __init__(self, client: ValhallaTraceClient) -> None:
        """! @brief Initialize posted speed-limit lookup.

        @param self Instance receiving the call.
        @param client Client for the required Valhalla REST operations.
        """
        self._client = client

    def lookup(self, trace: tuple[GeoPoint, ...]) -> RoadSpeedLimit | None:
        """! @brief Return the matched posted limit when the trace is unambiguous.

        @param self Instance receiving the call.
        @param trace Geographic positions in observation order, oldest first.
        @return Posted speed limit and road name, or None if no reliable limit is available.
        """
        if not trace:
            return None
        result = self._client.trace_attributes(
            {
                "shape": [
                    {"lat": math.degrees(p.latitude_rad), "lon": math.degrees(p.longitude_rad)}
                    for p in trace
                ],
                "shape_match": "map_snap",
                "costing": "auto",
                "best_paths": 2,
                "directions_options": {"units": "kilometers"},
                "filters": {
                    "action": "include",
                    "attributes": [
                        "edge.id",
                        "edge.names",
                        "edge.speed_limit",
                        "matched.type",
                        "matched.edge_index",
                        "matched.distance_from_trace_point",
                        "matched.begin_route_discontinuity",
                        "matched.end_route_discontinuity",
                    ],
                },
            }
        )
        confidence = result.get("confidence_score")
        if (
            not isinstance(confidence, (int, float))
            or isinstance(confidence, bool)
            or not math.isfinite(confidence)
            or not 0.8 <= confidence <= 1
        ):
            return None
        edge = _matched_edge(result)
        if edge is None or result.get("units") != "kilometers":
            return None
        alternatives = result.get("alternate_paths", [])
        if not isinstance(alternatives, list):
            return None
        for alternative in alternatives:
            if not isinstance(alternative, dict):
                return None
            other = _matched_edge(alternative)
            confidence = alternative.get("confidence_score", 0)
            if (
                not isinstance(confidence, (int, float))
                or isinstance(confidence, bool)
                or not math.isfinite(confidence)
            ):
                return None
            if confidence >= 0.9 and (
                other is None or other.get("id") is None or other.get("id") != edge.get("id")
            ):
                return None
        speed = edge.get("speed_limit")
        if (
            not isinstance(speed, (int, float))
            or isinstance(speed, bool)
            or not math.isfinite(speed)
            or not 0 < speed < 255
        ):
            return None
        names = edge.get("names", [])
        name = names[0] if isinstance(names, list) and names and isinstance(names[0], str) else ""
        return RoadSpeedLimit(speed / 3.6, name)
