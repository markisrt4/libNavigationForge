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
