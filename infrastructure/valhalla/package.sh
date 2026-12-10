#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
set -euo pipefail

source /recipe/toolchain.lock

git clone --no-checkout https://github.com/kevinkreiser/prime_server.git /src/prime_server
git -C /src/prime_server checkout --detach "$PRIME_SERVER_COMMIT"
git -C /src/prime_server submodule update --init --recursive
git clone --no-checkout https://github.com/valhalla/valhalla.git /src/valhalla
git -C /src/valhalla checkout --detach "$VALHALLA_COMMIT"

root=/opt/openroadcode/navigation
INSTALL_PREFIX="$root/valhalla" bash /recipe/build.sh
test -x "$root/valhalla/bin/valhalla_service"
# Consumers supply their output directory as a bind mount.
tar -C "$root" --owner=0 --group=0 -czf "/out/valhalla-${DISTRO}-${ARCH}.tar.gz" valhalla
printf 'revision=%s\ndistribution=%s\narchitecture=%s\nbuild_image=%s\nvalhalla_version=%s\nvalhalla=%s\nprime_server=%s\n' \
    "$REVISION" "$DISTRO" "$ARCH" "$BASE_IMAGE" "$VALHALLA_VERSION" "$VALHALLA_COMMIT" "$PRIME_SERVER_COMMIT" \
    > "/out/valhalla-${DISTRO}-${ARCH}.manifest"
