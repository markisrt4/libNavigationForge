# SPDX-FileCopyrightText: 2026 Mark G. Russell
# SPDX-License-Identifier: MIT

"""! @brief Prefer recent primary fixes and accept a fallback when they go stale."""

from __future__ import annotations

import logging
import math
import threading
from collections.abc import Callable
from functools import partial
from time import monotonic

from navigationforge.gnss import has_usable_position
from navigationforge.navigation_state import PositionState
from navigationforge.position_source_if import PositionSourceIf, PositionStateCallback


class FallbackPositionSource(PositionSourceIf):
    """! @brief Select usable fixes from two concurrently running position sources."""

    def __init__(
        self,
        primary: PositionSourceIf,
        fallback: PositionSourceIf,
        *,
        freshness_s: float = 10.0,
        clock: Callable[[], float] = monotonic,
    ) -> None:
        """! @brief Set up the source pair and the primary freshness window.

        @param self Position source being initialized.
        @param primary Preferred position source.
        @param fallback Source used when a usable primary fix is unavailable or stale.
        @param freshness_s Time in seconds for which a primary fix suppresses fallback reports.
        @param clock Monotonic clock returning seconds.
        """
        if primary is fallback:
            raise ValueError("Primary and fallback must be distinct position sources")
        if not math.isfinite(freshness_s) or freshness_s <= 0:
            raise ValueError("freshness_s must be finite and positive")
        self._primary, self._fallback = primary, fallback
        self._freshness_s, self._clock = freshness_s, clock
        self._lifecycle_lock = threading.RLock()
        self._delivery_lock = threading.RLock()
        self._callback: PositionStateCallback | None = None
        self._generation = 0
        self._primary_at: float | None = None
        self._enabled_sources: set[bool] = set()

    def start(self, callback: PositionStateCallback) -> None:
        """! @brief Start both sources and deliver normalized fixes from either one.

        @param self Position source receiving the call.
        @param callback Consumer invoked serially on provider threads. Manage the source
            lifecycle outside the callback.
        """
        with self._lifecycle_lock:
            with self._delivery_lock:
                if self._callback is not None:
                    return
                self._generation += 1
                generation = self._generation
                self._callback = callback
                self._primary_at = None
            started = False
            for source, primary in ((self._primary, True), (self._fallback, False)):
                with self._delivery_lock:
                    self._enabled_sources.add(primary)
                try:
                    source.start(partial(self._deliver, generation=generation, primary=primary))
                    started = True
                except Exception as error:
                    with self._delivery_lock:
                        self._enabled_sources.discard(primary)
                        if primary:
                            self._primary_at = None
                    logging.getLogger(__name__).warning(
                        "%s position source unavailable: %s",
                        "Primary" if primary else "Fallback",
                        error,
                    )
                    try:
                        source.stop()
                    except Exception:
                        logging.getLogger(__name__).exception("Position source cleanup failed")
            if not started:
                with self._delivery_lock:
                    self._callback = None
                raise RuntimeError("Neither position source could start")

    def stop(self) -> None:
        """! @brief Invalidate queued reports before stopping both providers.

        @param self Position source receiving the call.
        """
        with self._lifecycle_lock:
            with self._delivery_lock:
                self._generation += 1
                self._callback = None
                self._enabled_sources.clear()
                self._primary_at = None
            try:
                self._primary.stop()
            finally:
                self._fallback.stop()

    def _deliver(self, state: PositionState, generation: int, primary: bool) -> None:
        if not has_usable_position(state):
            return
        with self._delivery_lock:
            if (
                self._callback is None
                or generation != self._generation
                or primary not in self._enabled_sources
            ):
                return
            now = self._clock()
            if primary:
                self._primary_at = now
            elif self._primary_at is not None and now - self._primary_at < self._freshness_s:
                return
            self._callback(state)
