# libNavigationForge
Source-independent navigation, positioning, kinematics, orientation and tracking library

## Development and distribution

Runtime dependencies belong in pyproject.toml. Shared validation tools (Ruff,
mypy and pytest) are managed by Forge CI in a separate quality environment,
not by library extras. Forge CI onboarding is pending.

Build the library wheel without collecting dependency wheels:

```bash
python -m pip wheel --no-deps . -w dist/
```

Publish only the library wheel, source distribution and checksums. Do not
publish quality-tool wheels or virtual environments.
