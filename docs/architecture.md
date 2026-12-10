# Architecture

The generic foundation has no dependency on aviation, hardware, OpenRoadCode,
ADS-B or map rendering. Aviation consumes generic geospatial and orientation
primitives. OpenRoadCode owns adapters, receiver lifecycle and presentation.

## Contracts

- SI units, radians, UTC Unix timestamps.
- WGS84 geographic coordinates; explicit altitude reference.
- Spherical distance and bearing are approximations, not ellipsoidal geodesics.
- Scalar-first unit quaternions, active Z-Y-X Euler rotation.
- Motion vectors identify their frame. Orientation is body-to-local NED for
  aviation estimates. ECEF/ENU/NED vector rotations and bidirectional terrestrial WGS84 conversion are implemented. Body vector rotation uses quaternions; full frame composition remains future work.
- Missing measurements remain absent. Estimated attitude is not measured attitude.

## Application integration

The library owns geographic and motion values, coordinate transforms, route
contracts and geometry, estimation, simulation, and playback. OpenRoadCode
owns hardware acquisition, message transport, persistence, routing providers,
session lifecycle, renderer adapters, and user-selectable display units.

## Release scope

0.2.0 adds the shared SI route contracts, projection, and ground simulation.
The library also supports generic tracking, bounded prediction, aviation estimation and
direct-to navigation. This initial foundation is not the complete release.
Not intended for certified or safety-critical flight guidance.

## Tracking semantics

Historical interpolation uses spherical great-circle position and shortest-arc quaternion interpolation. Antipodal interpolation is undefined and rejected. Altitude is interpolated only when both references agree. Prediction uses local constant acceleration for at most three seconds by default; stale samples are returned with explicit freshness metadata. Predicted orientation is absent rather than presented as a fresh measurement. Position uncertainty is optional scalar standard deviation; full covariance propagation is not implemented.

Aviation estimates assume ground track approximates heading, flight-path angle approximates pitch, and coordinated turns approximate bank. These assumptions do not account for wind, angle of attack or sideslip. Flight-plan leg progress is spherical and ETA assumes constant ground speed directly toward the waypoint.


## Navigation clock and reference conventions

Published receive times are absolute wall-clock values. A legacy naive
`datetime` represents local wall-clock time at the producer and needs a
timezone before persistence or transmission. Estimators take elapsed seconds
between samples. Motion tracking accepts absolute Unix seconds or a monotonic
timebase chosen by the caller. A track and its query times must share that
timebase. Monotonic values are process-local and must never be stored as UTC.

Inertial estimation accepts normalized samples without owning receiver
connections, clocks, retry policies, or hardware. Stationary calibration
cannot identify arbitrary three-axis accelerometer biases from one static
pose. GNSS normalization accepts structural reports without a gpsd dependency.
Altitude without an identified datum uses `AltitudeReference.UNKNOWN`.
Pressure altitude, ellipsoid height, and mean-sea-level height are distinct.

## Geographic route contracts

`GeoPoint` stores WGS84 latitude in `[-π/2, π/2]` and normalizes
longitude to `[-π, π)`. Optional altitude is in meters and carries its
reference surface. Provider adapters can construct points with
`GeoPoint.from_degrees` before passing them into navigation algorithms.

`RouteGeometry` measures progress and surface distance in meters along
minor great-circle arcs. Traversal duration is elapsed time in seconds.
The initial bearing is clockwise from true north in `[0, 2π)`.
`RouteGeometry.project` reports along-route and off-route surface
distances with the same geometry used in playback. Neither operation uses
a wall clock. Playback clients supply their own elapsed or monotonic time.

Routing-provider requests, application guidance decisions, messaging,
and renderer commands are owned by application code. The library has
no application or provider dependency.

## Camera and provider integration

```mermaid
flowchart LR
    source[Application telemetry adapter] --> track[TrackedObjectSession]
    track --> pose[Camera pose geometry]
    pose --> renderer[Application renderer adapter]
    provider[Routing provider] --> route[RouteResult]
    route --> guidance[RouteGuidanceController]
```

<div class="forge-diagram-legend">

**Diagram legend:** Solid arrows indicate the flow of normalized telemetry, derived camera poses, or routing results between components. Rectangles represent application-owned adapters or library objects, as labeled. The diagram describes data flow, not ownership transfer or network transport.

</div>

Arrows show the flow of normalized observations, camera poses, or route results.
The application owns the source, clock, selection UI, rendering, and provider
configuration. Forge owns the SI geometry and can run without those adapters.

`TrackedObjectSession` holds a single selected source/object pair, rejects late
observations, and returns no pose for absent, stale, or future telemetry. Provide
timestamps on the same seconds timebase as the estimate query. Aircraft consumers
can inject `navigationforge.aviation.estimate_from_samples` to estimate missing
attitude from consecutive velocity observations.

Geographic camera positions carry their original altitude reference. Vertical
offsets require a known altitude value. Convert to ellipsoidal height before
passing a pose to an ellipsoid-based renderer. Offsets use meters and all angles
use radians. `CameraPose.orientation` maps camera forward/right/down into local
north/east/down. Heading is clockwise from true north, pitch is positive upward,
and roll is positive right wing down.

```python
from navigationforge.camera import chase_pose
from navigationforge.geospatial import AltitudeReference, GeoPoint

position = GeoPoint(0.6, -1.4, 1500, AltitudeReference.ELLIPSOID)
camera = chase_pose(position, course_rad=0.7, range_m=180, elevation_rad=0.22)
```

Use `cockpit_pose` for body-relative placement and free-look rotations,
`orbit_pose` for target-relative azimuth and elevation, and
`CameraPose.smooth` for time-based position and orientation blending.
`GeocoderIf` and `RouteProvider` define provider contracts.
`RouteGuidanceController` advances progress and maneuvers, computes remaining
distance, and applies route deviation hysteresis. `route_to_geojson` converts
route geometry to longitude/latitude degrees at the GeoJSON boundary.
`RouteTiming` estimates elapsed and remaining time in seconds from route
progress, preferring contiguous maneuver durations and falling back to
distance-proportional timing.

`ValhallaRouteCodec` converts REST payloads at the provider boundary and can
be used with a caller-owned HTTP transport. `GeographicBounds.local` provides
a nonwrapping SI rectangle for nearby queries. Split queries at the antimeridian
when the caller needs coverage on both sides of it.

### Route sessions and Valhalla providers

`NavigationSessionController` joins a `RouteProvider`, an existing
`RouteGuidanceController`, and a `ReroutePolicy`. The runtime supplies each
position and its guidance state from the same observation. The policy waits
for sustained off-route guidance, spaces retries by a cooldown, and preserves
the active route on failed recalculation. The runtime owns scheduling and
calls the session from its navigation thread.

`ValhallaRouteProvider` implements the provider interface using
`ValhallaRouteCodec` and an injected REST client. Call `refresh_status()`
to probe the service before the first route request. The same ORC HTTP client
can be passed to `ValhallaSpeedLimitProvider`, which returns posted speed in
meters per second when map matching identifies the road with sufficient
confidence. ORC can keep configuring the existing endpoint and converting
domain values for publication and display.

### Position fallback and journey estimates

`FallbackPositionSource` runs two `PositionSourceIf` implementations. A valid,
uncached primary fix suppresses fallback reports until the freshness window
expires. Subsequent valid primary fixes resume priority. The caller wires the
concrete sources and owns the source lifecycle.

`estimate_journey` calculates a route through `RouteProvider`, then derives
arrival and leave-by times from the route duration and arrival buffer.
Elapsed time is applied in UTC so daylight-saving transitions preserve
the actual trip duration. Calendar selection, destination resolution, caching
and reminders belong to the caller.
### Offline address resolution

`SqliteGeocoder` implements `GeocoderIf` against the deployed OpenRoadCode
search index. It resolves street addresses and looks up exact place names
using the existing `address` and `place` tables. The caller supplies the
database path and owns deployment. Lookup opens the index read-only, closes
the connection after each query, and converts coordinates in degrees to
the library's `GeoPoint` representation.
