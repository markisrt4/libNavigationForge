# libNavigationForge
Source-independent navigation, positioning, kinematics, orientation and tracking library.

See the [architecture and SI contracts](docs/architecture.md) for units, frames,
route planning, and application integration.

## Development and distribution

Runtime dependencies belong in pyproject.toml. Shared validation tools (Ruff,
mypy and pytest) are managed by Forge CI in a separate quality environment,
not by library extras. The GitHub quality workflow runs the same configured
Ruff, strict mypy, and pytest checks on Ubuntu.

Run the configured checks from a separate quality environment:

```bash
ruff check
ruff format --check
mypy --strict
python -m pytest
git diff --check
```

Build the library wheel without collecting dependency wheels:

```bash
python -m pip wheel --no-deps . -w dist/
```

Publish only the library wheel, source distribution and checksums. Do not
publish quality-tool wheels or virtual environments.

See [architecture](docs/architecture.md#camera-and-provider-integration) for
the tracked-object session, geographic camera API, and routing provider contracts.
