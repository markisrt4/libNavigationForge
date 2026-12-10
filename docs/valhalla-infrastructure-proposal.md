# Valhalla infrastructure migration proposal

Move Valhalla build and release ownership from OpenRoadCode to libNavigationForge.
Run compilation and routing-data generation in GitHub Actions. Deploy the resulting
binary and compatible routing data on the vehicle so routing works offline.

This proposal uses OpenRoadCode revision
[`d66a115`](https://github.com/markisrt4/OpenRoadCode/tree/d66a11546190727a20a3451830ff7e56245df0ec).
libNavigationForge already provides `ValhallaRouteCodec` for translating REST
payloads. The build and release tooling can live alongside it without changing
the Python package or requiring callers to install a native library into Python.

## Port inventory

| Area | Existing OpenRoadCode implementation | Proposed ownership |
| --- | --- | --- |
| Linux build | `development/containers/valhalla/` and the Valhalla portions of `scripts/installers/install_navigation_stack.sh` and `tools/map_builder/toolchain.lock` | libNavigationForge owns the builder image, Valhalla and prime_server pins, build scripts, target dependencies, and release checks. |
| Native releases | `.github/workflows/navigation-binaries.yml` builds a combined MapLibre and Valhalla package | libNavigationForge publishes standalone Valhalla packages. OpenRoadCode can assemble its existing combined archive from the published package during transition. |
| Routing data | `tools/map_builder/builder/build.py` generates configuration, admins, timezones and routing tiles. `builder/validate.py` tests the resulting service. `.github/workflows/build-regional-navigation-data.yml` packages the whole region. | libNavigationForge owns a routing-data command accepting a prepared PBF and output directory, plus the Valhalla-specific validation. OpenRoadCode keeps the regional pack assembly and calls the new command with the same prepared PBF it uses today. |
| Runtime | `scripts/runtime/start_valhalla.sh`, `scripts/systemd/install_valhalla_systemd.sh`, and `scripts/runit/openroadcode-valhalla/` | Port reusable launch and installation logic. Keep OpenRoadCode's deployed paths, service names, and start/stop entry points through thin wrappers where needed. |
| Termux | Valhalla and prime_server portions of `development/termux/build_navigation_stack.sh`, `development/termux/patches/valhalla-streampos.patch`, and `scripts/runtime/prepare_termux_valhalla.py` | Port the native recipe, patch, and config relocation. Keep the device build available until a Termux-native artifact is verified on-device. |
| Application integration | OpenRoadCode HTTP client, route planning and speed-limit providers, configuration, and their tests | Keep the current consumer code and REST contract in OpenRoadCode. |

Port the Valhalla-specific setup and tests with each slice. Keep renderer,
search, terrain, imagery, and map packaging in OpenRoadCode.

## Cloud builds and releases

Reuse the existing GitHub Actions targets for Debian 13 and Ubuntu 24.04 on
AMD64 and ARM64. Start with the pinned Valhalla 3.8.3 and prime_server revisions
from the existing toolchain lock. Build native packages on matching runners
using the existing target containers. Validate library resolution in a clean
target image and start the service against a small graph. Publish versioned
release assets with SHA-256 checksums and a manifest recording both upstream
commits, the builder revision, target architecture, and distribution.

Run regional graph generation independently of native compilation, using the
corresponding release's tools. Record the PBF digest and builder release in the
data manifest. Exercise `/status`, `/route`, and `/trace_attributes` using
requests within the fixture's coverage. Preserve the `valhalla/` deployment
layout and verify the runtime and graph together before publishing. Pin the
binary and data revisions together in each OpenRoadCode release so a previously
validated pair can be restored.

## OpenRoadCode cutover

1. Publish and validate a libNavigationForge Valhalla package for each Linux
   target. Keep the binary tree rooted at `valhalla/`.
2. Update OpenRoadCode's binary packaging job to fetch and verify a pinned
   Valhalla package while it builds MapLibre. Preserve the existing combined
   archive format and use the pinned package identity in the component version
   so changing Valhalla produces a new release tag. The existing device installer
   can then keep finding its normal OpenRoadCode release and install paths.
3. Switch the map builder to the extracted routing-data command. Keep the
   existing regional manifest, deployment paths, and consumer-facing bundle
   layout. Compare route and speed-limit responses on the same PBF before
   retiring the old build path.
4. Verify installation and startup on Linux and Termux, then retire the
   Valhalla-specific build code in OpenRoadCode once package installation and
   rollback have been exercised. Keep the Termux device-build fallback until
   a compatible release is available.

The application continues to use `[services.navigation.route_planning].base_url` in
`config/runtime.toml`, which defaults to `http://127.0.0.1:8002`. A hosted
Valhalla endpoint could use that setting if needed. Cloud builds with local
deployment preserve offline routing and avoid introducing a hosted runtime
dependency.

The first implementation slice is the standalone Linux build and release.
Termux distribution and independent publication of regional graphs can follow
after OpenRoadCode consumes a verified Linux release.

## Linux package contract

The Valhalla Linux packages workflow builds and smoke-tests the four Linux
targets. Branch builds upload artifacts for review. Pushing a `valhalla-*` tag
on a reviewed revision also publishes the tested files as a prerelease.
Each archive is named `valhalla-<distribution>-<architecture>.tar.gz` and
contains a single `valhalla/` tree, built with the same install prefix used
by OpenRoadCode. The matching `.manifest` records the build revision, source
pins, distribution, architecture, and base image. The release's `SHA256SUMS`
covers both files.

OpenRoadCode's packaging job can verify the manifest and checksum, extract the
tree into its existing staging directory, and ship its normal combined archive.
The Linux workflow exercises the local HTTP API against a synthetic road graph.
Regional data generation, device installation, and Termux remain separate
integration steps.

## Regional graph commands

Put the Valhalla tools from the matching binary release on `PATH`, including
their runtime libraries, then supply the same prepared PBF used to build the
regional map pack.

```bash
python -m navigationforge.valhalla_graph build /data/region.osm.pbf /data/output/valhalla
python -m navigationforge.valhalla_graph validate /data/output/valhalla
```

The build requires a new output directory. It stages and validates the graph
before publishing it there. It writes the existing `valhalla.json`, `tiles/`,
`tiles.tar`, `admins.sqlite`, and `timezones.sqlite` layout. The config points
to the output directory by absolute path. Deployment to another location
must rewrite the graph paths before starting the service, as for existing ORC
map packs. Validation checks the graph files and SQLite integrity. The existing
Linux package smoke workflow exercises the live HTTP service separately.

### Graph component test

On Debian or Ubuntu, install or extract the matching Valhalla Linux archive.
From the repository root, source the host setup script and run the test in the
same shell with your Forge CI Python environment active.

```bash
git switch feature/navigation-utilities
source .venv-quality/bin/activate
source scripts/setup_valhalla_host.sh &&
    python -m pytest infrastructure/valhalla/test_graph_component.py -q
```

The setup script checks the Valhalla executables, installs the host packages
through APT, and sets `PATH` and `LD_LIBRARY_PATH` for the current shell.
It defaults to `/opt/openroadcode/navigation/valhalla`. If you extracted the
archive elsewhere, pass its `valhalla` directory as the first argument, for
example `source scripts/setup_valhalla_host.sh /path/to/valhalla`. The timezone
builder downloads a boundary archive from GitHub, so the graph build needs
network access.

The test creates a PBF from the checked-in synthetic road, builds and validates
the graph through the CLI, and starts Valhalla on a temporary loopback port
using the published graph configuration. It checks the status endpoint and
routes along the fixture road. Run this test explicitly when validating the
graph port.
