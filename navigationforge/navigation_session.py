# SPDX-FileCopyrightText: 2026 Mark G. Russell
# SPDX-License-Identifier: MIT

"""! @brief Coordinate an active destination, route guidance and rerouting."""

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
    """! @brief Current destination, travel mode and active route."""

    destination: GeoPoint
    travel_mode: TravelMode
    route: RouteResult


class NavigationSessionController:
    """! @brief Manage route replacement. Call from the navigation runtime's owning thread."""

    def __init__(
        self,
        provider: RouteProvider,
        guidance_controller: RouteGuidanceController,
        reroute_policy: ReroutePolicy,
        *,
        on_route_changed: Callable[[RouteResult], None] | None = None,
    ) -> None:
        """! @brief Initialize a session without an active destination.

        @param self Instance receiving the call.
        @param provider Provider that calculates initial and replacement routes.
        @param guidance_controller Guidance controller that receives new routes.
        @param reroute_policy Policy that determines when to recalculate.
        @param on_route_changed Optional callback invoked after a route is installed.
        """
        self._provider = provider
        self._guidance = guidance_controller
        self._reroute_policy = reroute_policy
        self._on_route_changed = on_route_changed
        self._state: NavigationSessionState | None = None

    @property
    def state(self) -> NavigationSessionState | None:
        """! @brief Expose the active navigation session.

        @param self Instance receiving the call.
        @return Current session state, or None if no session is active.
        """
        return self._state

    def start(self, request: RouteRequest, *, route: RouteResult | None = None) -> RouteResult:
        """! @brief Start a session with a precomputed route or calculate one synchronously.

        @param self Instance receiving the call.
        @param request Origin, destination and travel mode.
        @param route Optional precomputed route. When omitted, calculate it synchronously.
        @return Installed initial route.
        """
        active_route = route if route is not None else self._provider.calculate_route(request)
        self._activate(request, active_route)
        self._reroute_policy.reset()
        if self._on_route_changed is not None:
            self._on_route_changed(active_route)
        return active_route

    def cancel(self) -> None:
        """! @brief End the session and discard its rerouting history.

        @param self Instance receiving the call.
        """
        self._state = None
        self._reroute_policy.reset()

    def update(self, position: GeoPoint, guidance: RouteGuidanceState) -> RouteResult | None:
        """! @brief Apply current guidance and return the replacement route when rerouting succeeds.

        @param self Instance receiving the call.
        @param position Current position to use as the origin for recalculation.
        @param guidance Guidance state for the same position observation.
        @return Installed replacement route, or None if no reroute is requested.
        """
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
