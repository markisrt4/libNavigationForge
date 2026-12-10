# SPDX-License-Identifier: MIT

"""! @brief Calculate arrival and departure times using a route provider."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from math import isfinite

from navigationforge.route_planning import RouteRequest
from navigationforge.route_provider import RouteProvider


@dataclass(frozen=True, slots=True)
class JourneyEta:
    """! @brief Route duration, estimated arrival and latest departure."""

    travel_seconds: float
    arrival_at: datetime
    leave_by: datetime


def estimate_journey(
    provider: RouteProvider,
    request: RouteRequest,
    *,
    departure_at: datetime,
    arrive_by: datetime,
    arrival_buffer_seconds: float = 600.0,
) -> JourneyEta:
    """! @brief Calculate a journey estimate independently of the active route session.

    @param provider Route provider used to estimate the trip duration.
    @param request Origin, destination and travel mode.
    @param departure_at Timezone-aware time at which the planned trip begins.
    @param arrive_by Timezone-aware appointment or arrival deadline.
    @param arrival_buffer_seconds Extra time to allow before the deadline, in seconds.
    @return Arrival in the departure timezone and leave-by time in the deadline timezone.
    """
    if departure_at.utcoffset() is None or arrive_by.utcoffset() is None:
        raise ValueError("Journey times must be timezone-aware")
    if not isfinite(arrival_buffer_seconds) or arrival_buffer_seconds < 0:
        raise ValueError("Arrival buffer must be finite and nonnegative")

    travel_seconds = provider.calculate_route(request).duration_s
    if not isfinite(travel_seconds) or travel_seconds < 0:
        raise ValueError("Route duration must be finite and nonnegative")

    travel = timedelta(seconds=travel_seconds)
    buffer = timedelta(seconds=arrival_buffer_seconds)
    arrival = departure_at.astimezone(UTC) + travel
    leave_by = arrive_by.astimezone(UTC) - travel - buffer
    return JourneyEta(
        travel_seconds,
        arrival.astimezone(departure_at.tzinfo),
        leave_by.astimezone(arrive_by.tzinfo),
    )
