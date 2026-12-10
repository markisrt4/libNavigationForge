# SPDX-FileCopyrightText: 2026 Mark G. Russell
# SPDX-License-Identifier: MIT

"""Routing through an injected Valhalla REST client."""

from __future__ import annotations

from typing import Any, Protocol

from navigationforge.route_planning import RouteRequest, RouteResult
from navigationforge.route_provider import RouteProvider
from navigationforge.valhalla import ValhallaRouteCodec


class ValhallaRouteClient(Protocol):
    """Operations required from a Valhalla client."""

    def status(self) -> dict[str, Any]: ...

    def route(self, request: dict[str, Any]) -> dict[str, Any]: ...


class ValhallaRouteProvider(RouteProvider):
    """Implement route calculation and track the last observed service status."""

    def __init__(self, client: ValhallaRouteClient) -> None:
        self._client = client
        self._status_message: str | None = "Valhalla availability has not been checked"

    @property
    def is_available(self) -> bool:
        return self._status_message is None

    @property
    def status_message(self) -> str | None:
        return self._status_message

    def refresh_status(self) -> bool:
        """Probe Valhalla and record the result."""
        try:
            self._client.status()
        except Exception as exc:
            self._status_message = str(exc) or type(exc).__name__
        else:
            self._status_message = None
        return self.is_available

    def calculate_route(self, request: RouteRequest) -> RouteResult:
        """Send a request and decode the result into SI units."""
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
