# SPDX-FileCopyrightText: 2026 Mark G. Russell
# SPDX-License-Identifier: MIT

"""! @brief Provider contract for calculating routes."""

from __future__ import annotations

from abc import ABC, abstractmethod

from navigationforge.route_planning import (
    RouteRequest,
    RouteResult,
)


class RouteProvider(ABC):
    """! @brief Calculate routes between geographic locations."""

    @property
    @abstractmethod
    def is_available(self) -> bool:
        """! @brief Return whether route planning is currently available.

        @param self Route provider instance.
        @return True when route planning is available, otherwise False.
        """
        ...

    @property
    @abstractmethod
    def status_message(self) -> str | None:
        """! @brief Return an availability or error message, if applicable.

        @param self Route provider instance.
        @return Human-readable status, or ``None`` when no message applies.
        """
        ...

    @abstractmethod
    def calculate_route(
        self,
        request: RouteRequest,
    ) -> RouteResult:
        """! @brief Calculate a route.

        @param self Route provider instance.
        @param request Origin, destination, and travel mode.
        @return Calculated route.
        """
        ...
