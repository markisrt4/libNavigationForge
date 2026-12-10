# SPDX-FileCopyrightText: 2026 Mark G. Russell
# SPDX-License-Identifier: MIT

"""! @brief Policy for deciding when sustained off-route guidance warrants rerouting."""

from __future__ import annotations

import math
import time
from collections.abc import Callable

from navigationforge.route_guidance import RouteGuidanceState


class ReroutePolicy:
    """! @brief Request rerouting only after a sustained off-route condition."""

    def __init__(
        self,
        *,
        off_route_delay_s: float = 3.0,
        cooldown_s: float = 10.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """! @brief Configure the delay and cooldown for reroute attempts.

        @param self Instance receiving the call.
        @param off_route_delay_s Minimum continuous time off-route in seconds.
        @param cooldown_s Minimum time between attempts in seconds.
        @param clock Monotonic clock returning seconds.
        """
        if not math.isfinite(off_route_delay_s) or off_route_delay_s < 0.0:
            raise ValueError("off_route_delay_s must be finite and nonnegative")
        if not math.isfinite(cooldown_s) or cooldown_s < 0.0:
            raise ValueError("cooldown_s must be finite and nonnegative")

        self._off_route_delay_s = off_route_delay_s
        self._cooldown_s = cooldown_s
        self._clock = clock
        self._off_route_since: float | None = None
        self._last_reroute_at: float | None = None
        self._reroute_pending = False

    def update(self, state: RouteGuidanceState) -> bool:
        """! @brief Return True once when current state warrants a reroute request.

        @param self Instance receiving the call.
        @param state Latest route guidance observation.
        @return True when a new reroute should start.
        """
        now = self._clock()

        if state.route_complete or not state.off_route:
            self._off_route_since = None
            return False

        if self._off_route_since is None:
            self._off_route_since = now

        if self._reroute_pending:
            return False

        if now - self._off_route_since < self._off_route_delay_s:
            return False

        if self._last_reroute_at is not None and now - self._last_reroute_at < self._cooldown_s:
            return False

        self._reroute_pending = True
        self._last_reroute_at = now
        return True

    def reroute_completed(self) -> None:
        """! @brief Clear pending state after a replacement route is installed.

        @param self Instance receiving the call.
        """
        self._reroute_pending = False
        self._off_route_since = None

    def reroute_failed(self) -> None:
        """! @brief Allow another attempt after cooldown if rerouting fails.

        @param self Instance receiving the call.
        """
        self._reroute_pending = False

    def reset(self) -> None:
        """! @brief Reset all route-session-specific policy state.

        @param self Instance receiving the call.
        """
        self._off_route_since = None
        self._last_reroute_at = None
        self._reroute_pending = False
