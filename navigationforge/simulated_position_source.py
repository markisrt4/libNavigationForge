# SPDX-FileCopyrightText: 2026 Mark G. Russell
# SPDX-License-Identifier: MIT

"""! @brief Simulated geographic position source for navigation development."""

from __future__ import annotations

import math
import threading

from navigationforge.navigation_state import PositionState
from navigationforge.position_source_if import PositionSourceIf, PositionStateCallback
from navigationforge.route_geometry import RouteGeometry
from navigationforge.route_simulation_if import RouteSimulationIf


class SimulatedPositionSource(PositionSourceIf, RouteSimulationIf):
    """! @brief Publish deterministic geographic position updates without a receiver."""

    def __init__(
        self,
        profile: str = "driving",
        latitude_rad: float = math.radians(42.8028),
        longitude_rad: float = math.radians(-83.0127),
        speed_mps: float = 13.4,
        course_rad: float = math.pi,
        update_rate_hz: float = 5.0,
    ) -> None:
        """! @brief Configure the free-running position profile and reporting rate.

        @param self Instance receiving the call.
        @param profile Position pattern, either driving or stationary.
        @param latitude_rad Reference latitude in radians.
        @param longitude_rad Reference longitude in radians.
        @param speed_mps Baseline speed in meters per second for the compatibility field.
        @param course_rad True course in radians for the compatibility field.
        @param update_rate_hz Positive reporting frequency in hertz.
        """
        if update_rate_hz <= 0:
            raise ValueError("update_rate_hz must be greater than zero")
        self._profile = profile.strip().lower()
        self._latitude_rad = latitude_rad
        self._longitude_rad = longitude_rad
        # Retained temporarily for runtime-config compatibility while simulated
        # ground motion moves to its own source.
        self._speed_mps = speed_mps
        self._course_rad = course_rad
        self._period_s = 1.0 / update_rate_hz
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._route_lock = threading.Lock()
        self._route: RouteGeometry | None = None
        self._route_progress_m = 0.0
        self._route_total_m = 0.0
        self._route_speed_mps = 0.0

    def start(self, callback: PositionStateCallback) -> None:
        """! @brief Start a reporting worker if one is not already running.

        @param self Instance receiving the call.
        @param callback Receiver invoked by the worker for each simulated position report.
        """
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run,
            args=(callback,),
            name="simulated-position",
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        """! @brief Signal the position worker to stop and wait briefly when called from another
            thread.

        @param self Instance receiving the call.
        """
        self._stop_event.set()
        thread = self._thread
        if thread is not None and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=max(1.0, self._period_s * 2.0))
        self._thread = None

    def follow_route(self, route: RouteGeometry, *, time_scale: float = 60.0) -> None:
        """! @brief Drive simulated position along a calculated route shape.

        @param self Instance receiving the call.
        @param route Path and nominal duration used for playback.
        @param time_scale Finite positive ratio of nominal route time to playback time.
        """
        if not math.isfinite(time_scale) or time_scale <= 0.0:
            raise ValueError("time_scale must be greater than zero")
        if len(route.shape) < 2:
            raise ValueError("route shape must contain at least two points")

        total_m = route.length_m
        simulated_duration_s = max(self._period_s, route.duration_s / time_scale)
        with self._route_lock:
            self._route = route
            self._route_progress_m = 0.0
            self._route_total_m = total_m
            self._route_speed_mps = total_m / simulated_duration_s

    def stop_route(self) -> None:
        """! @brief Return to the configured free-running simulation profile.

        @param self Instance receiving the call.
        """
        with self._route_lock:
            self._route = None
            self._route_progress_m = 0.0
            self._route_total_m = 0.0
            self._route_speed_mps = 0.0

    def _run(self, callback: PositionStateCallback) -> None:
        phase = 0.0
        while not self._stop_event.is_set():
            route_state = self._route_state()
            if route_state is not None:
                latitude, longitude, speed_mps, course_rad = route_state
                source = "route-simulation"
            else:
                if self._profile == "stationary":
                    latitude = self._latitude_rad
                    longitude = self._longitude_rad
                elif self._profile == "driving":
                    phase += 0.04
                    latitude = self._latitude_rad + math.radians(0.002) * math.sin(phase)
                    longitude = self._longitude_rad + math.radians(0.002) * math.cos(phase)
                else:
                    raise ValueError(f"unsupported simulated GPS profile: {self._profile}")
                speed_mps = self._speed_mps + 1.5 * math.sin(phase)
                course_rad = self._course_rad
                source = "simulation"

            callback(
                PositionState(
                    latitude_rad=latitude,
                    longitude_rad=longitude,
                    altitude_m=180.0 + 8.0 * math.sin(phase * 0.5),
                    speed_mps=speed_mps,
                    course_rad=course_rad,
                    fix_mode=3,
                    satellites_visible=12,
                    satellites_used=9,
                    accuracy_m=3.0,
                    source=source,
                )
            )
            self._stop_event.wait(self._period_s)

    def _route_state(self) -> tuple[float, float, float, float] | None:
        with self._route_lock:
            route = self._route
            if route is None:
                return None
            progress_m = min(self._route_progress_m, self._route_total_m)
            point, course = route.position_at(progress_m)
            speed_mps = 0.0 if progress_m >= self._route_total_m else self._route_speed_mps
            self._route_progress_m = min(
                self._route_total_m,
                progress_m + self._route_speed_mps * self._period_s,
            )
            return (
                point.latitude_rad,
                point.longitude_rad,
                speed_mps,
                course,
            )
