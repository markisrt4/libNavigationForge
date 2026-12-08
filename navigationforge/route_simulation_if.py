# SPDX-FileCopyrightText: 2026 Mark G. Russell
# SPDX-License-Identifier: MIT

"""! @brief Development-only contract for driving simulated navigation along a route."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from navigationforge.route_geometry import RouteGeometry


@runtime_checkable
class RouteSimulationIf(Protocol):
    """! @brief Allow a navigation input source to follow an already-calculated route."""

    def follow_route(self, route: RouteGeometry, *, time_scale: float = 60.0) -> None:
        """! @brief Begin following ``route`` at an accelerated simulation rate.

        @param self Simulated navigation source.
        @param route Calculated route to traverse.
        @param time_scale Simulation speed multiplier relative to real time.
        """
        ...

    def stop_route(self) -> None:
        """! @brief Stop route following and return to the source's normal simulation.

        @param self Simulated navigation source.
        """
        ...
