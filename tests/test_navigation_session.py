# SPDX-FileCopyrightText: 2026 Mark G. Russell
# SPDX-License-Identifier: MIT

from dataclasses import replace

from navigationforge.geospatial import GeoPoint
from navigationforge.navigation_session import NavigationSessionController
from navigationforge.reroute_policy import ReroutePolicy
from navigationforge.route_guidance import RouteGuidanceController
from navigationforge.route_planning import RouteRequest, RouteResult, TravelMode
from navigationforge.route_provider import RouteProvider


class RecordingProvider(RouteProvider):
    is_available = True
    status_message = None

    def __init__(self) -> None:
        self.requests: list[RouteRequest] = []
        self.fail = True

    def calculate_route(self, request: RouteRequest) -> RouteResult:
        self.requests.append(request)
        if self.fail:
            raise RuntimeError("routing unavailable")
        return RouteResult(1000, 100, (request.origin, request.destination), ())


def test_session_retries_after_cooldown_and_keeps_destination() -> None:
    origin = GeoPoint.from_degrees(42, -83)
    destination = GeoPoint.from_degrees(42, -82.98)
    off_route = GeoPoint.from_degrees(42.01, -82.99)
    initial = RouteResult(1000, 100, (origin, destination), ())
    guidance = RouteGuidanceController(initial)
    provider = RecordingProvider()
    time_s = 0.0
    notifications: list[RouteResult] = []
    session = NavigationSessionController(
        provider,
        guidance,
        ReroutePolicy(clock=lambda: time_s),
        on_route_changed=notifications.append,
    )
    session.start(RouteRequest(origin, destination, TravelMode.BICYCLE), route=initial)
    observed = guidance.update(off_route)
    assert observed.off_route
    assert session.update(off_route, observed) is None
    time_s = 3.0
    try:
        session.update(off_route, observed)
    except RuntimeError as exc:
        assert str(exc) == "routing unavailable"
    else:
        raise AssertionError("expected route failure")
    assert session.state is not None and session.state.route == initial
    assert notifications == [initial]
    provider.fail = False
    time_s = 12.0
    assert session.update(off_route, observed) is None
    time_s = 13.0
    replacement = session.update(off_route, observed)
    assert replacement is not None
    assert provider.requests == [RouteRequest(off_route, destination, TravelMode.BICYCLE)] * 2
    assert notifications == [initial, replacement]
    assert not guidance.update(off_route).off_route
    assert session.update(off_route, replace(observed, route_complete=True)) is None
    session.cancel()
    assert session.state is None
    assert session.update(off_route, observed) is None
