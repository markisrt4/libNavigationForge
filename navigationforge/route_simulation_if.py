# SPDX-FileCopyrightText: 2026 Mark G. Russell
# SPDX-License-Identifier: MIT

"""Development-only contract for driving simulated navigation along a route."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from navigationforge.route_geometry import RouteGeometry


@runtime_checkable
class RouteSimulationIf(Protocol):
    """Allow a navigation input source to follow an already-calculated route."""

    def follow_route(self, route: RouteGeometry, *, time_scale: float = 60.0) -> None:
        """Begin following ``route`` at an accelerated simulation rate.

        @param route Calculated route to traverse.
        @param time_scale Simulation speed multiplier relative to real time.
        """
        ...

    def stop_route(self) -> None:
        """Stop route following and return to the source's normal simulation."""
        ...
