# SPDX-License-Identifier: MIT

import json
import sqlite3
from contextlib import closing
from datetime import datetime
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
    def start(self, callback: PositionStateCallback) -> None:
        self.publish = callback

    def stop(self) -> None:
        pass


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
    old_callback = primary.publish
    source.stop()
    source.start(fixes.append)
    old_callback(primary_fix)
    fallback.publish(fallback_fix)
    assert fixes == [fallback_fix, primary_fix, fallback_fix, fallback_fix]
    source.stop()


class TwoHourProvider(RouteProvider):
    is_available = True
    status_message = None

    def calculate_route(self, request: RouteRequest) -> RouteResult:
        return RouteResult(100_000, 7200, (request.origin, request.destination), ())


def test_journey_eta_applies_elapsed_time_across_daylight_saving() -> None:
    zone = ZoneInfo("America/Detroit")
    departure = datetime(2026, 3, 8, 1, 30, tzinfo=zone)
    deadline = datetime(2026, 3, 8, 5, 0, tzinfo=zone)
    request = RouteRequest(GeoPoint.from_degrees(42, -83), GeoPoint.from_degrees(43, -83))
    estimate = estimate_journey(
        TwoHourProvider(), request, departure_at=departure, arrive_by=deadline
    )
    assert estimate.travel_seconds == 7200
    assert estimate.arrival_at == datetime(2026, 3, 8, 4, 30, tzinfo=zone)
    assert estimate.leave_by == datetime(2026, 3, 8, 1, 50, tzinfo=zone)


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
