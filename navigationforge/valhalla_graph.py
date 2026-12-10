# SPDX-FileCopyrightText: 2026 Mark G. Russell
# SPDX-License-Identifier: MIT

"""! @brief Build and validate regional Valhalla data from a prepared OSM PBF."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import subprocess
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

_TIMEZONE_TOOLS = ("spatialite", "spatialite_tool", "curl", "unzip", "pkg-config")

_GRAPH_PATHS = {
    "tile_dir": "tiles",
    "tile_extract": "tiles.tar",
    "admin": "admins.sqlite",
    "timezone": "timezones.sqlite",
}


def validate_graph(root: Path) -> dict[str, int]:
    """! @brief Check the regional Valhalla files before deployment.

    @param root Directory containing the graph configuration, tiles and databases.
    @return Tile file count and extract size in bytes.
    """
    with (root / "valhalla.json").open(encoding="utf-8") as stream:
        config = json.load(stream)
    if not isinstance(config, dict) or not isinstance(config.get("mjolnir"), dict):
        raise ValueError("Valhalla configuration is missing the mjolnir section")

    tile_count = sum(path.is_file() for path in (root / "tiles").rglob("*"))
    if not tile_count:
        raise ValueError("Valhalla tile directory is empty")

    for name in ("admins.sqlite", "timezones.sqlite"):
        database = root / name
        if database.stat().st_size == 0:
            raise ValueError(f"Empty Valhalla database: {database}")
        with closing(sqlite3.connect(f"{database.resolve().as_uri()}?mode=ro", uri=True)) as db:
            if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError(f"SQLite integrity check failed: {database}")

    extract_bytes = (root / "tiles.tar").stat().st_size
    if not extract_bytes:
        raise ValueError("Valhalla tile extract is empty")
    return {"tile_files": tile_count, "extract_bytes": extract_bytes}


def build_graph(pbf: Path, output: Path) -> dict[str, int]:
    """! @brief Generate and publish a validated graph in a new directory.

    @param pbf Prepared regional OSM PBF to use for both admins and routing tiles.
    @param output New graph directory on the same filesystem as the staging area.
    @return Tile file count and extract size in bytes after validation.
    """
    pbf = pbf.resolve(strict=True)
    if not pbf.is_file() or not pbf.stat().st_size:
        raise ValueError(f"Expected a nonempty OSM PBF file: {pbf}")

    output = output.absolute()
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Graph output already exists: {output}")
    missing = [command for command in _TIMEZONE_TOOLS if shutil.which(command) is None]
    if missing:
        raise FileNotFoundError(
            f"Missing Valhalla timezone build tools on PATH: {', '.join(missing)}. "
            "On Debian or Ubuntu, install spatialite-bin, curl, unzip, and pkg-config."
        )
    output.parent.mkdir(parents=True, exist_ok=True)

    with TemporaryDirectory(prefix=".valhalla-", dir=output.parent) as temporary:
        stage = Path(temporary) / "graph"
        (stage / "tiles").mkdir(parents=True)
        config_path = stage / "valhalla.json"
        command = ["valhalla_build_config"]
        for key, name in _GRAPH_PATHS.items():
            command.extend((f"--mjolnir-{key.replace('_', '-')}", str(stage / name)))
        with config_path.open("w", encoding="utf-8") as config_out:
            subprocess.run(command, check=True, stdout=config_out)
        # Valhalla's timezone script downloads and removes files in its working directory.
        timezone_work = Path(temporary) / "timezone-build"
        timezone_work.mkdir()
        timezone_db = stage / "timezones.sqlite"
        with timezone_db.open("wb") as timezone_out:
            subprocess.run(
                ["valhalla_build_timezones"],
                check=True,
                stdout=timezone_out,
                cwd=timezone_work,
                env={**os.environ, "TMPDIR": str(timezone_work)},
            )
        if not timezone_db.stat().st_size:
            raise ValueError("valhalla_build_timezones produced an empty database")
        for command_name in ("valhalla_build_admins", "valhalla_build_tiles"):
            subprocess.run([command_name, "-c", str(config_path), str(pbf)], check=True)
        subprocess.run(["valhalla_build_extract", "-c", str(config_path), "-v"], check=True)

        stats = validate_graph(stage)
        config = json.loads(config_path.read_text(encoding="utf-8"))
        for key, name in _GRAPH_PATHS.items():
            config["mjolnir"][key] = str(output / name)
        config_path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
        stage.rename(output)
    return stats


def main() -> None:
    """! @brief Build or validate a graph using the Valhalla tools on PATH."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build")
    build.add_argument("pbf", type=Path)
    build.add_argument("output", type=Path)
    validate = commands.add_parser("validate")
    validate.add_argument("directory", type=Path)
    args = parser.parse_args()
    if args.command == "build":
        stats = build_graph(args.pbf, args.output)
    else:
        stats = validate_graph(args.directory)
    print(json.dumps(stats))


if __name__ == "__main__":
    main()
