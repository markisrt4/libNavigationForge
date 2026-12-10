# SPDX-FileCopyrightText: 2026 Mark G. Russell
# SPDX-License-Identifier: MIT

"""Coordinate an active destination, route guidance and rerouting."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from navigationforge.geospatial import GeoPoint
from navigationforge.reroute_policy import ReroutePolicy
from navigationforge.route_guidance import RouteGuidanceController, RouteGuidanceState
from navigationforge.route_planning import RouteRequest, RouteResult, TravelMode
from navigationforge.route_provider import RouteProvider


@dataclass(frozen=True, slots=True)
class NavigationSessionState:
    """Current destination, travel mode and active route."""

    destination: GeoPoint
    travel_mode: TravelMode
    route: RouteResult


class NavigationSessionController:
    """Manage route replacement. Call from the navigation runtime's owning thread."""

    def __init__(
        self,
        provider: RouteProvider,
        guidance_controller: RouteGuidanceController,
        reroute_policy: ReroutePolicy,
        *,
        on_route_changed: Callable[[RouteResult], None] | None = None,
    ) -> None:
        self._provider = provider
        self._guidance = guidance_controller
        self._reroute_policy = reroute_policy
        self._on_route_changed = on_route_changed
        self._state: NavigationSessionState | None = None

    @property
    def state(self) -> NavigationSessionState | None:
        return self._state

    def start(self, request: RouteRequest, *, route: RouteResult | None = None) -> RouteResult:
        """Start a session with a precomputed route or calculate one synchronously."""
        active_route = route if route is not None else self._provider.calculate_route(request)
        self._activate(request, active_route)
        self._reroute_policy.reset()
        if self._on_route_changed is not None:
            self._on_route_changed(active_route)
        return active_route

    def cancel(self) -> None:
        """End the session and discard its rerouting history."""
        self._state = None
        self._reroute_policy.reset()

    def update(self, position: GeoPoint, guidance: RouteGuidanceState) -> RouteResult | None:
        """Apply current guidance and return the replacement route when rerouting succeeds."""
        state = self._state
        if state is None or not self._reroute_policy.update(guidance):
            return None

        request = RouteRequest(position, state.destination, state.travel_mode)
        try:
            route = self._provider.calculate_route(request)
            self._activate(request, route)
        except Exception:
            self._reroute_policy.reroute_failed()
            raise

        self._reroute_policy.reroute_completed()
        if self._on_route_changed is not None:
            self._on_route_changed(route)
        return route

    def _activate(self, request: RouteRequest, route: RouteResult) -> None:
        self._guidance.replace_route(route)
        self._state = NavigationSessionState(request.destination, request.travel_mode, route)
