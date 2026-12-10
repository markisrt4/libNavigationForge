#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Source this script so the Valhalla paths stay active in the current shell.

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    printf 'Usage: source scripts/setup_valhalla_host.sh [valhalla-prefix]\n' >&2
    exit 2
fi

_navigationforge_setup_valhalla_host() {
    if (( $# > 1 )); then
        printf 'Usage: source scripts/setup_valhalla_host.sh [valhalla-prefix]\n' >&2
        return 2
    fi

    local prefix="${1:-/opt/openroadcode/navigation/valhalla}"
    local executable
    local -a apt=(apt-get)
    local -a missing=()

    if ! prefix="$(cd -- "$prefix" 2>/dev/null && pwd -P)"; then
        printf 'Valhalla installation directory unavailable: %s\n' \
            "${1:-/opt/openroadcode/navigation/valhalla}" >&2
        printf 'Install or extract the matching Linux package and pass its valhalla directory.\n' >&2
        return 1
    fi
    for executable in valhalla_build_config valhalla_build_timezones valhalla_build_admins \
        valhalla_build_tiles valhalla_build_extract valhalla_service; do
        if [[ ! -x "$prefix/bin/$executable" ]]; then
            missing+=("$executable")
        fi
    done
    if (( ${#missing[@]} )); then
        printf 'Missing Valhalla executables in %s/bin: %s\n' "$prefix" "${missing[*]}" >&2
        return 1
    fi

    if ! command -v apt-get >/dev/null; then
        printf 'Host package setup requires apt-get on Debian or Ubuntu.\n' >&2
        return 1
    fi
    if (( EUID != 0 )); then
        apt=(sudo apt-get)
    fi
    "${apt[@]}" update || return
    "${apt[@]}" install -y --no-install-recommends \
        osmium-tool spatialite-bin curl unzip pkg-config \
        libboost-all-dev libprotobuf-dev libsqlite3-dev libspatialite-dev \
        libcurl4-openssl-dev libssl-dev liblz4-dev libxxhash-dev \
        libzmq3-dev libczmq-dev libgeotiff-dev libluajit-5.1-dev || return

    export PATH="$prefix/bin:$PATH"
    export LD_LIBRARY_PATH="$prefix/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
    printf 'Valhalla host tools ready from %s\n' "$prefix"
}

if _navigationforge_setup_valhalla_host "$@"; then
    unset -f _navigationforge_setup_valhalla_host
else
    unset -f _navigationforge_setup_valhalla_host
    return 1
fi
