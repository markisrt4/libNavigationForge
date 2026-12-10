# SPDX-License-Identifier: MIT

"""Opt-in component test requiring native Valhalla tools and osmium on PATH."""

import json
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import OpenerDirector, ProxyHandler, Request, build_opener

import pytest


def _unused_loopback_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])


def _wait_for_status(
    client: OpenerDirector, service: subprocess.Popen[bytes], endpoint: str
) -> None:
    deadline = time.monotonic() + 20.0
    last_error = "no response"
    while service.poll() is None and time.monotonic() < deadline:
        try:
            with client.open(f"{endpoint}/status", timeout=1) as response:
                if response.status == 200:
                    return
                last_error = f"HTTP {response.status}"
        except (URLError, TimeoutError) as exc:
            last_error = str(exc)
        time.sleep(0.25)

    exit_code = service.poll()
    if exit_code is not None:
        raise AssertionError(f"Valhalla exited with code {exit_code} before serving /status")
    raise AssertionError(f"Valhalla /status was not ready at {endpoint}: {last_error}")


def test_published_graph_serves_a_route(tmp_path: Path) -> None:
    commands = (
        "osmium",
        "spatialite",
        "spatialite_tool",
        "curl",
        "unzip",
        "pkg-config",
        "valhalla_build_config",
        "valhalla_build_timezones",
        "valhalla_build_admins",
        "valhalla_build_tiles",
        "valhalla_build_extract",
        "valhalla_service",
    )
    missing = [command for command in commands if shutil.which(command) is None]
    if missing:
        pytest.fail(
            f"Missing native tools on PATH: {', '.join(missing)}. "
            "On Debian or Ubuntu, source scripts/setup_valhalla_host.sh "
            "with your Valhalla installation prefix.",
            pytrace=False,
        )

    fixture = Path(__file__).with_name("smoke.osm").resolve()
    pbf = tmp_path / "fixture.osm.pbf"
    graph = tmp_path / "valhalla"
    subprocess.run(["osmium", "cat", str(fixture), "-o", str(pbf)], check=True, timeout=30)
    subprocess.run(
        [sys.executable, "-m", "navigationforge.valhalla_graph", "build", str(pbf), str(graph)],
        check=True,
        timeout=600,
    )
    subprocess.run(
        [sys.executable, "-m", "navigationforge.valhalla_graph", "validate", str(graph)],
        check=True,
        timeout=30,
    )

    config_path = graph / "valhalla.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    for key, filename in (
        ("tile_dir", "tiles"),
        ("tile_extract", "tiles.tar"),
        ("admin", "admins.sqlite"),
        ("timezone", "timezones.sqlite"),
    ):
        assert Path(config["mjolnir"][key]) == graph / filename

    port = _unused_loopback_port()
    config["httpd"]["service"].update(
        listen=f"tcp://127.0.0.1:{port}",
        loopback="ipc://loopback",
        interrupt="ipc://interrupt",
    )
    # Valhalla workers create separate ZeroMQ contexts. Relative IPC paths
    # let those contexts communicate while keeping sockets in the test directory.
    for worker in ("loki", "thor", "odin", "meili"):
        config[worker]["service"]["proxy"] = f"ipc://{worker}"
    config_path.write_text(json.dumps(config), encoding="utf-8")
    endpoint = f"http://127.0.0.1:{port}"
    client = build_opener(ProxyHandler({}))
    request = Request(
        f"{endpoint}/route",
        data=json.dumps(
            {
                "locations": [
                    {"lat": 42.3300, "lon": -83.0499},
                    {"lat": 42.3300, "lon": -83.0481},
                ],
                "costing": "auto",
            }
        ).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )

    log = tmp_path / "valhalla.log"
    with log.open("wb") as output:
        service = subprocess.Popen(
            ["valhalla_service", str(config_path), "1"],
            cwd=tmp_path,
            stdout=output,
            stderr=subprocess.STDOUT,
        )
        try:
            _wait_for_status(client, service, endpoint)
            try:
                with client.open(request, timeout=10) as response:
                    route = json.load(response)
            except HTTPError as exc:
                with exc:
                    detail = exc.read(4096).decode("utf-8", errors="replace")
                raise AssertionError(f"Valhalla /route returned HTTP {exc.code}: {detail}") from exc
            assert route["trip"]["legs"], "Valhalla /route returned no legs"
        except (AssertionError, OSError, ValueError, KeyError) as exc:
            service_log = log.read_text(encoding="utf-8", errors="replace")
            raise AssertionError(f"{exc}\nValhalla service log:\n{service_log}") from exc
        finally:
            if service.poll() is None:
                service.terminate()
                try:
                    service.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    service.kill()
                    service.wait()
