#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
set -euo pipefail

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends curl jq osmium-tool libboost-all-dev \
    libprotobuf-dev libsqlite3-dev libspatialite-dev libcurl4-openssl-dev \
    libssl-dev liblz4-dev libxxhash-dev libzmq3-dev libczmq-dev libgeotiff-dev libluajit-5.1-dev

root=/opt/openroadcode/navigation
mkdir -p "$root"
tar -xzf "/out/valhalla-${DISTRO}-${ARCH}.tar.gz" -C "$root"
export LD_LIBRARY_PATH="$root/valhalla/lib"
export PATH="$root/valhalla/bin:$PATH"
dependencies=$(ldd "$root/valhalla/bin/valhalla_service")
printf '%s\n' "$dependencies"
if grep -q 'not found' <<< "$dependencies"; then
    exit 1
fi

cd "$(mktemp -d)"
mkdir tiles
osmium cat /recipe/smoke.osm -o fixture.osm.pbf
valhalla_build_config --mjolnir-tile-dir "$PWD/tiles" > valhalla.json
valhalla_build_tiles -c valhalla.json fixture.osm.pbf
valhalla_service valhalla.json 1 > service.log 2>&1 &
service_pid=$!
trap 'kill "$service_pid" 2>/dev/null || true; cat service.log' EXIT
endpoint=http://127.0.0.1:8002
curl --fail --silent --show-error --retry 20 --retry-connrefused --retry-delay 1 \
    --max-time 5 "$endpoint/status" > /dev/null
curl --fail --silent --show-error --max-time 10 -H 'Content-Type: application/json' \
    --data '{"locations":[{"lat":42.3300,"lon":-83.0499},{"lat":42.3300,"lon":-83.0481}],"costing":"auto"}' \
    "$endpoint/route" | jq -e '.trip.legs | length > 0'
curl --fail --silent --show-error --max-time 10 -H 'Content-Type: application/json' \
    --data '{"shape":[{"lat":42.3300,"lon":-83.0499},{"lat":42.3300,"lon":-83.0490},{"lat":42.3300,"lon":-83.0481}],"costing":"auto","shape_match":"map_snap"}' \
    "$endpoint/trace_attributes" | jq -e '.edges | length > 0'
