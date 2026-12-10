# SPDX-FileCopyrightText: 2026 Mark G. Russell
# SPDX-License-Identifier: MIT
"""Provider turn codes become stable visual hints without parsing road text."""

from typing import Any

import pytest

from navigationforge.route_planning import GeoPoint, RouteRequest, RouteTurn
from navigationforge.valhalla import ValhallaRouteCodec
from navigationforge.valhalla_provider import ValhallaRouteProvider
from navigationforge.valhalla_speed_limit import RoadSpeedLimit, ValhallaSpeedLimitProvider


@pytest.mark.parametrize(
    "code,turn",
    [
        (15, RouteTurn.LEFT),
        (10, RouteTurn.RIGHT),
        (8, RouteTurn.STRAIGHT),
        (13, RouteTurn.U_TURN),
        (26, RouteTurn.ROUNDABOUT),
        (4, RouteTurn.ARRIVE),
        (None, RouteTurn.UNKNOWN),
        (999, RouteTurn.UNKNOWN),
        (True, RouteTurn.UNKNOWN),
    ],
)
def test_typed_direction_is_provider_data_not_instruction_guessing(
    code: int | None, turn: RouteTurn
) -> None:
    result = ValhallaRouteCodec._parse_maneuver(
        {
            "type": code,
            "instruction": "Continue onto Left Street",
            "street_names": ["", "Left Street"],
        }
    )
    assert result is not None
    assert result.turn == turn
    assert result.road_name == "Left Street"


def test_multileg_route_converts_units_and_rebases_maneuver_indexes() -> None:
    route = ValhallaRouteCodec.decode_route(
        {
            "trip": {
                "summary": {"length": 2.0, "time": 90.0},
                "legs": [
                    {"shape": "???A"},
                    {
                        "shape": "?A?A",
                        "maneuvers": [
                            {
                                "instruction": "Continue",
                                "length": 0.5,
                                "time": 20.0,
                                "begin_shape_index": 0,
                                "end_shape_index": 1,
                            }
                        ],
                    },
                ],
            }
        }
    )
    assert route.distance_m == pytest.approx(3218.688)
    assert route.duration_s == 90.0
    assert len(route.shape) == 3
    assert route.maneuvers[0].distance_m == pytest.approx(804.672)
    assert route.maneuvers[0].begin_shape_index == 1
    assert route.maneuvers[0].end_shape_index == 2


def test_provider_and_speed_limit_reuse_client_without_network() -> None:
    origin = GeoPoint.from_degrees(42, -83)
    destination = GeoPoint.from_degrees(42, -82.99)

    class Client:
        def status(self) -> dict[str, Any]:
            return {"version": "3.8.3"}

        def route(self, request: dict[str, Any]) -> dict[str, Any]:
            assert request["costing"] == "auto"
            return {"trip": {"summary": {"length": 1}, "legs": [{"shape": "???A"}]}}

        def trace_attributes(self, request: dict[str, Any]) -> dict[str, Any]:
            assert "edge.speed_limit" in request["filters"]["attributes"]
            return {
                "confidence_score": 1,
                "units": "kilometers",
                "edges": [{"id": 1, "speed_limit": 36, "speed": 50, "names": ["Main St"]}],
                "matched_points": [
                    {"type": "matched", "edge_index": 0, "distance_from_trace_point": 2}
                ],
            }

    client = Client()
    provider = ValhallaRouteProvider(client)
    assert not provider.is_available
    assert provider.refresh_status()
    assert provider.calculate_route(RouteRequest(origin, destination)).distance_m == 1609.344
    assert ValhallaSpeedLimitProvider(client).lookup((origin, destination)) == RoadSpeedLimit(
        10, "Main St"
    )
