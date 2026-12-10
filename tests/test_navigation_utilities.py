# SPDX-License-Identifier: MIT

import json
import sqlite3
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from navigationforge.fallback_position_source import FallbackPositionSource
from navigationforge.geospatial import GeoPoint
from navigationforge.journey_eta import estimate_journey
from navigationforge.navigation_state import PositionState
from navigationforge.position_source_if import PositionSourceIf, PositionStateCallback
from navigationforge.route_planning import RouteRequest, RouteResult
from navigationforge.route_provider import RouteProvider
from navigationforge.valhalla_graph import validate_graph


class PositionSource(PositionSourceIf):
    def __init__(self, *, fail_start: bool = False) -> None:
        self.fail_start = fail_start
        self.stop_calls = 0

    def start(self, callback: PositionStateCallback) -> None:
        self.publish = callback
        if self.fail_start:
            raise OSError("position source unavailable")

    def stop(self) -> None:
        self.stop_calls += 1


def test_fallback_resumes_after_primary_stales_and_drops_old_callbacks() -> None:
    primary, fallback = PositionSource(), PositionSource()
    now = 0.0
    source = FallbackPositionSource(primary, fallback, freshness_s=10, clock=lambda: now)
    fixes: list[PositionState] = []
    source.start(fixes.append)
    primary_fix = PositionState(latitude_rad=0.1, longitude_rad=0.2, fix_mode=3, source="primary")
    fallback_fix = PositionState(latitude_rad=0.1, longitude_rad=0.3, fix_mode=3, source="fallback")

    fallback.publish(fallback_fix)
    primary.publish(primary_fix)
    now = 9.0
    fallback.publish(fallback_fix)
    assert fixes == [fallback_fix, primary_fix]
    now = 10.0
    fallback.publish(fallback_fix)
    primary.publish(primary_fix)
    fallback.publish(fallback_fix)
    old_callback = primary.publish
    source.stop()
    source.start(fixes.append)
    old_callback(primary_fix)
    fallback.publish(fallback_fix)
    assert fixes == [fallback_fix, primary_fix, fallback_fix, primary_fix, fallback_fix]
    source.stop()


_VALID_FIX = PositionState(latitude_rad=0.1, longitude_rad=0.2, fix_mode=3)


@pytest.mark.parametrize(
    "invalid",
    [
        replace(_VALID_FIX, fix_mode=1),
        replace(_VALID_FIX, is_cached=True),
        replace(_VALID_FIX, latitude_rad=None),
        replace(_VALID_FIX, longitude_rad=float("nan")),
        replace(_VALID_FIX, latitude_rad=2.0),
        replace(_VALID_FIX, longitude_rad=4.0),
    ],
)
def test_unusable_primary_fix_does_not_suppress_fallback(invalid: PositionState) -> None:
    primary, fallback = PositionSource(), PositionSource()
    source = FallbackPositionSource(primary, fallback)
    fixes: list[PositionState] = []
    fix = _VALID_FIX
    source.start(fixes.append)
    try:
        primary.publish(invalid)
        fallback.publish(fix)
        assert fixes == [fix]
    finally:
        source.stop()


@pytest.mark.parametrize("primary_fails", [True, False])
def test_failed_provider_cannot_publish_and_other_source_remains_available(
    primary_fails: bool,
) -> None:
    primary = PositionSource(fail_start=primary_fails)
    fallback = PositionSource(fail_start=not primary_fails)
    failed, working = (primary, fallback) if primary_fails else (fallback, primary)
    source = FallbackPositionSource(primary, fallback)
    fixes: list[PositionState] = []
    fix = PositionState(latitude_rad=0.1, longitude_rad=0.2, fix_mode=3)
    source.start(fixes.append)
    try:
        failed.publish(fix)
        working.publish(fix)
        assert failed.stop_calls == 1
        assert fixes == [fix]
    finally:
        source.stop()


def test_both_sources_failing_start_allows_clean_retry() -> None:
    primary, fallback = PositionSource(fail_start=True), PositionSource(fail_start=True)
    source = FallbackPositionSource(primary, fallback)
    fixes: list[PositionState] = []
    fix = PositionState(latitude_rad=0.1, longitude_rad=0.2, fix_mode=3)
    with pytest.raises(RuntimeError, match="Neither position source could start"):
        source.start(fixes.append)
    assert primary.stop_calls == fallback.stop_calls == 1

    old_primary, old_fallback = primary.publish, fallback.publish
    primary.fail_start = fallback.fail_start = False
    source.start(fixes.append)
    try:
        old_primary(fix)
        old_fallback(fix)
        fallback.publish(fix)
        assert fixes == [fix]
    finally:
        source.stop()


class DurationProvider(RouteProvider):
    is_available = True
    status_message = None

    def __init__(self, duration_s: float = 7200) -> None:
        self.duration_s = duration_s

    def calculate_route(self, request: RouteRequest) -> RouteResult:
        return RouteResult(100_000, self.duration_s, (request.origin, request.destination), ())


def test_journey_eta_applies_elapsed_time_across_daylight_saving() -> None:
    zone = ZoneInfo("America/Detroit")
    departure = datetime(2026, 3, 8, 1, 30, tzinfo=zone)
    deadline = datetime(2026, 3, 8, 5, 0, tzinfo=zone)
    request = RouteRequest(GeoPoint.from_degrees(42, -83), GeoPoint.from_degrees(43, -83))
    estimate = estimate_journey(
        DurationProvider(), request, departure_at=departure, arrive_by=deadline
    )
    assert estimate.travel_seconds == 7200
    assert estimate.arrival_at == datetime(2026, 3, 8, 4, 30, tzinfo=zone)
    assert estimate.leave_by == datetime(2026, 3, 8, 1, 50, tzinfo=zone)


def test_journey_eta_applies_custom_buffer_only_to_leave_by() -> None:
    request = RouteRequest(GeoPoint.from_degrees(42, -83), GeoPoint.from_degrees(43, -83))
    estimate = estimate_journey(
        DurationProvider(1800),
        request,
        departure_at=datetime(2026, 6, 1, 8, tzinfo=UTC),
        arrive_by=datetime(2026, 6, 1, 10, tzinfo=UTC),
        arrival_buffer_seconds=120,
    )
    assert estimate.arrival_at == datetime(2026, 6, 1, 8, 30, tzinfo=UTC)
    assert estimate.leave_by == datetime(2026, 6, 1, 9, 28, tzinfo=UTC)


@pytest.mark.parametrize("duration", [-1.0, float("nan"), float("inf")])
def test_journey_eta_rejects_invalid_route_duration(duration: float) -> None:
    request = RouteRequest(GeoPoint.from_degrees(42, -83), GeoPoint.from_degrees(43, -83))
    when = datetime(2026, 6, 1, 8, tzinfo=UTC)
    with pytest.raises(ValueError, match="Route duration"):
        estimate_journey(DurationProvider(duration), request, departure_at=when, arrive_by=when)


@pytest.mark.parametrize("naive_departure", [True, False])
def test_journey_eta_rejects_naive_times(naive_departure: bool) -> None:
    request = RouteRequest(GeoPoint.from_degrees(42, -83), GeoPoint.from_degrees(43, -83))
    naive = datetime(2026, 6, 1, 8)
    aware = naive.replace(tzinfo=UTC)
    departure, deadline = (naive, aware) if naive_departure else (aware, naive)
    with pytest.raises(ValueError, match="timezone-aware"):
        estimate_journey(DurationProvider(), request, departure_at=departure, arrive_by=deadline)


def test_graph_validation_checks_tiles_extract_and_sqlite(tmp_path: Path) -> None:
    (tmp_path / "tiles").mkdir()
    (tmp_path / "tiles" / "graph.gph").write_bytes(b"tile fixture")
    (tmp_path / "tiles.tar").write_bytes(b"extract fixture")
    (tmp_path / "valhalla.json").write_text(json.dumps({"mjolnir": {}}), encoding="utf-8")
    for database in ("admins.sqlite", "timezones.sqlite"):
        with closing(sqlite3.connect(tmp_path / database)) as connection:
            connection.execute("CREATE TABLE fixture (id INTEGER PRIMARY KEY)")
    assert validate_graph(tmp_path) == {"tile_files": 1, "extract_bytes": 15}

    (tmp_path / "timezones.sqlite").write_bytes(b"")
    with pytest.raises(ValueError, match="Empty Valhalla database"):
        validate_graph(tmp_path)
