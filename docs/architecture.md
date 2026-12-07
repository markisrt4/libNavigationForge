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

## Migration

The ORC audit identified duplicate geographic types, miles in routing contracts,
UI imports in geocoding and routing, and hardware Vector3 coupling. Extract
positioning, orientation, calibration, simulation, routing, guidance and geocoding
incrementally with their tests. Leave MapLibre, Cesium and service composition in ORC.

## Release scope

0.1.0 targets generic tracking, bounded prediction, aviation estimation and
direct-to navigation. This initial foundation is not the complete release.
Not intended for certified or safety-critical flight guidance.

## Tracking semantics

Historical interpolation uses spherical great-circle position and shortest-arc quaternion interpolation. Antipodal interpolation is undefined and rejected. Altitude is interpolated only when both references agree. Prediction uses local constant acceleration for at most three seconds by default; stale samples are returned with explicit freshness metadata. Predicted orientation is absent rather than presented as a fresh measurement. Position uncertainty is optional scalar standard deviation; full covariance propagation is not implemented.

Aviation estimates assume ground track approximates heading, flight-path angle approximates pitch, and coordinated turns approximate bank. These assumptions do not account for wind, angle of attack or sideslip. Flight-plan leg progress is spherical and ETA assumes constant ground speed directly toward the waypoint.


## ORC compatibility extraction

The complementary filter, legacy degree-based state contracts, position source
interfaces and playback arbitration originate in OpenRoadCode. The generic
route geometry uses radians and meters; adapters must convert legacy degrees
explicitly. Inertial estimation accepts samples and caller-provided timestamps,
without owning receiver connections, clocks, retry policies or hardware.
Stationary calibration retains the original gravity-magnitude assumption and
cannot identify arbitrary three-axis accelerometer biases from one static pose.
GNSS normalization accepts structural reports without a gpsd dependency.
Legacy position conversion deliberately does not invent vertical velocity or an
altitude datum. Original ORC implementations remain until integration validation.
