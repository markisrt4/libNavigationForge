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
  aviation estimates. General frame transformations remain future work.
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
