# libNavigationForge
Source-independent navigation, positioning, kinematics, orientation and tracking library.

See the [architecture and SI contracts](docs/architecture.md) for units, frames,
route planning, and application integration.

## Development and distribution

Runtime dependencies belong in pyproject.toml. Shared validation tools (Ruff,
mypy and pytest) are managed by Forge CI in a separate quality environment. The quality extra provides the timezone
database used by the DST test. The GitHub quality workflow runs the same
configured Ruff, strict mypy, and pytest checks on Ubuntu.

Provision with `ci/forge setup --extra quality`, then run the configured checks
from the quality environment:

```bash
ruff check
ruff format --check
mypy --strict
python -m pytest
git diff --check
```

Prepare and verify the Python release assets from the repository root with
Python 3.12+ and an empty `dist/release/` directory:

```bash
bash scripts/install_forge_ci.sh && ci/forge setup --extra quality && bash scripts/package_release.sh
```

The same command builds the wheel and source distribution in the **Python
package release** workflow. It installs each into a fresh environment and
checks the metadata, typing marker, and public navigation imports before
writing `dist/release/SHA256SUMS`. Dispatch with publication enabled from `main`
after the matching `v<version>` tag points to that revision. Native Valhalla packages
use their own `valhalla-*` tags and workflow.

See [architecture](docs/architecture.md#camera-and-provider-integration) for
the tracked-object session, geographic camera API, and routing provider contracts.
