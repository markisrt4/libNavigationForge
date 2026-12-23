#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

# Use an empty distribution directory so stale packages cannot be released.
mkdir -p dist
shopt -s nullglob dotglob
existing=(dist/*)
if (( ${#existing[@]} )); then
    echo "Move existing files out of dist before packaging." >&2
    exit 1
fi

export SOURCE_DATE_EPOCH
SOURCE_DATE_EPOCH="$(git show -s --format=%ct HEAD)"
ci/forge build

version="$(.venv-quality/bin/python -I -c \
    'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["project"]["version"])')"
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
wheels=(dist/*.whl)
sdists=(dist/*.tar.gz)
[[ ${#wheels[@]} == 1 && ${#sdists[@]} == 1 ]]
wheel="libnavigationforge-$version-py3-none-any.whl"
sdist="libnavigationforge-$version.tar.gz"
[[ "${wheels[0]}" == "dist/$wheel" && "${sdists[0]}" == "dist/$sdist" ]]

work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
for asset in "$wheel" "$sdist"; do
    package="$PWD/dist/$asset"
    environment="$work/$asset.venv"
    .venv-quality/bin/python -I -m venv "$environment"
    (
        cd "$work"
        "$environment/bin/python" -I -m pip install --no-deps "$package"
        "$environment/bin/python" -I -m pip check
        "$environment/bin/python" -I - "$version" <<'PY'
import sqlite3
import sys
from contextlib import closing
from importlib.metadata import metadata
from importlib.resources import files
from pathlib import Path
from tempfile import TemporaryDirectory

from navigationforge.fallback_position_source import FallbackPositionSource
from navigationforge.geospatial import GeoPoint
from navigationforge.sqlite_geocoder import SqliteGeocoder
from navigationforge.valhalla_graph import build_graph
from navigationforge.valhalla_provider import ValhallaRouteProvider

package = metadata("libNavigationForge")
assert package["Version"] == sys.argv[1]
assert package["Requires-Python"] == ">=3.12"
assert package["License-Expression"] == "MIT"
assert not package.get_all("Requires-Dist")
assert files("navigationforge").joinpath("py.typed").is_file()
assert all(callable(api) for api in (FallbackPositionSource, ValhallaRouteProvider, build_graph))
with TemporaryDirectory() as work:
    index = Path(work) / "search.sqlite"
    with closing(sqlite3.connect(index)) as db:
        db.executescript("""
            CREATE TABLE place (
                name TEXT, kind TEXT, state TEXT, country TEXT, latitude REAL, longitude REAL
            );
            INSERT INTO place VALUES ('Detroit', 'city', 'MI', 'US', 42, -83);
        """)
    result = SqliteGeocoder(index).geocode("Detroit")
    assert result is not None and result.position == GeoPoint.from_degrees(42, -83)
PY
    )
done

(
    cd dist
    sha256sum "$wheel" "$sdist" > SHA256SUMS
    sha256sum --strict -c SHA256SUMS
)
