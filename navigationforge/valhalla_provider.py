# SPDX-FileCopyrightText: 2026 Mark G. Russell
# SPDX-License-Identifier: MIT

"""! @brief Routing through an injected Valhalla REST client."""

from __future__ import annotations

from typing import Any, Protocol

from navigationforge.route_planning import RouteRequest, RouteResult
from navigationforge.route_provider import RouteProvider
from navigationforge.valhalla import ValhallaRouteCodec


class ValhallaRouteClient(Protocol):
    """! @brief Operations required from a Valhalla client."""

    def status(self) -> dict[str, Any]:
        """! @brief Request Valhalla service status.

        @param self Instance receiving the call.
        @return Decoded JSON status response.
        """
        ...

    def route(self, request: dict[str, Any]) -> dict[str, Any]:
        """! @brief Submit a route request to Valhalla.

        @param self Instance receiving the call.
        @param request Encoded Valhalla REST request.
        @return Decoded JSON route response.
        """
        ...


class ValhallaRouteProvider(RouteProvider):
    """! @brief Implement route calculation and track the last observed service status."""

    def __init__(self, client: ValhallaRouteClient) -> None:
        """! @brief Initialize a provider with unchecked service status.

        @param self Instance receiving the call.
        @param client Client for the required Valhalla REST operations.
        """
        self._client = client
        self._status_message: str | None = "Valhalla availability has not been checked"

    @property
    def is_available(self) -> bool:
        """! @brief Report the latest observed routing availability.

        @param self Instance receiving the call.
        @return True after the latest probe or calculation succeeds.
        """
        return self._status_message is None

    @property
    def status_message(self) -> str | None:
        """! @brief Describe the current routing availability state.

        @param self Instance receiving the call.
        @return Availability explanation, or None when the provider is available.
        """
        return self._status_message

    def refresh_status(self) -> bool:
        """! @brief Probe Valhalla and record the result.

        @param self Instance receiving the call.
        @return True when the service status probe succeeds.
        """
        try:
            self._client.status()
        except Exception as exc:
            self._status_message = str(exc) or type(exc).__name__
        else:
            self._status_message = None
        return self.is_available

    def calculate_route(self, request: RouteRequest) -> RouteResult:
        """! @brief Send a request and decode the result into SI units.

        @param self Instance receiving the call.
        @param request Origin, destination and travel mode.
        @return Calculated route with distances in meters and durations in seconds.
        """
        try:
            payload = self._client.route(ValhallaRouteCodec.encode_request(request))
            route = ValhallaRouteCodec.decode_route(payload)
            if len(route.shape) < 2:
                raise ValueError("Valhalla route shape must contain at least two points")
        except Exception as exc:
            self._status_message = str(exc) or type(exc).__name__
            raise

        self._status_message = None
        return route
