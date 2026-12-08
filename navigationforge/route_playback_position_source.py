# SPDX-FileCopyrightText: 2026 Mark G. Russell
# SPDX-License-Identifier: MIT

"""! @brief Select live or route-generated positions without changing the live provider."""

from __future__ import annotations

import threading

from navigationforge.navigation_state import PositionState
from navigationforge.position_source_if import PositionSourceIf, PositionStateCallback
from navigationforge.route_geometry import RouteGeometry
from navigationforge.route_simulation_if import RouteSimulationIf
from navigationforge.simulated_position_source import SimulatedPositionSource


class RoutePlaybackPositionSource(PositionSourceIf, RouteSimulationIf):
    """! @brief Keep live GPS running while route playback temporarily replaces delivery."""

    def __init__(
        self,
        live_source: PositionSourceIf,
        simulator: SimulatedPositionSource | None = None,
    ) -> None:
        """! @brief Configure the live source and route simulator.

        @param self Instance receiving the call.
        @param live_source Position provider used when route playback is inactive.
        @param simulator Optional simulator used for playback, with a default instance created when
            omitted.
        """
        self._live_source = live_source
        self._simulator = simulator if simulator is not None else SimulatedPositionSource()
        self._lifecycle_lock = threading.RLock()
        self._delivery_lock = threading.RLock()
        self._callback: PositionStateCallback | None = None
        self._generation = 0
        self._playback_generation = 0
        self._playing = False

    def start(self, callback: PositionStateCallback) -> None:
        """! @brief Start live delivery; restarting never resumes an old simulation.

        @param self Instance receiving the call.
        @param callback Receiver for position reports from the active producer.
        """
        with self._lifecycle_lock:
            with self._delivery_lock:
                if self._callback is not None:
                    return
                self._generation += 1
                generation = self._generation
                self._callback = callback
            try:
                self._live_source.start(lambda state: self._deliver(state, generation, None))
            except BaseException:
                self.stop()
                raise

    def stop(self) -> None:
        """! @brief Invalidate pending reports and stop both position producers.

        @param self Instance receiving the call.
        """
        with self._lifecycle_lock:
            with self._delivery_lock:
                self._callback = None
                self._generation += 1
            try:
                self.stop_route()
            finally:
                self._live_source.stop()

    def follow_route(self, route: RouteGeometry, *, time_scale: float = 60.0) -> None:
        """! @brief Play a route locally while the live source continues receiving GPS.

        @param self Instance receiving the call.
        @param route Geographic path and nominal traversal duration to simulate.
        @param time_scale Positive ratio of nominal route time to playback time.
        """
        with self._lifecycle_lock:
            if self._callback is None:
                raise RuntimeError("position source is not running")
            self.stop_route()
            self._simulator.follow_route(route, time_scale=time_scale)
            with self._delivery_lock:
                self._playing = True
                generation = self._generation
                playback_generation = self._playback_generation
            try:
                self._simulator.start(
                    lambda state: self._deliver(state, generation, playback_generation)
                )
            except BaseException:
                self.stop_route()
                raise

    def stop_route(self) -> None:
        """! @brief Resume delivery of fresh live reports and reject stale playback reports.

        @param self Instance receiving the call.
        """
        with self._lifecycle_lock:
            with self._delivery_lock:
                self._playing = False
                self._playback_generation += 1
            self._simulator.stop()
            self._simulator.stop_route()

    def _deliver(
        self, state: PositionState, generation: int, playback_generation: int | None
    ) -> None:
        with self._delivery_lock:
            callback = self._callback
            if callback is None or generation != self._generation:
                return
            if playback_generation is None:
                if self._playing:
                    return
            elif not self._playing or playback_generation != self._playback_generation:
                return
            callback(state)
