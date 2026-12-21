#!/bin/sh
# SPDX-License-Identifier: Apache-2.0. Copyright (c) 2026 Erick Jung.
#
# Fetches pinned third-party reference language sources into gitignored
# directories (luau/src and lua/src). Never committed to the repository.
#
# Usage:
#   ./scripts/fetch-deps.sh [--force]
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
FORCE=0
if [ "${1:-}" = "--force" ]; then
    FORCE=1
fi

LUAU_VERSION="0.741"
LUAU_URL="https://github.com/luau-lang/luau/archive/refs/tags/${LUAU_VERSION}.tar.gz"

LUA_VERSION="5.5.1"
LUA_URL="https://www.lua.org/ftp/lua-${LUA_VERSION}.tar.gz"

TMP=$(mktemp -d 2>/dev/null || mktemp -d -t tork-bench-deps)
trap 'rm -rf "$TMP"' EXIT INT TERM HUP

fetch() {
    url="$1"
    out="$2"
    if command -v curl >/dev/null 2>&1; then
        curl -fsSL --retry 3 -o "$out" "$url"
    elif command -v wget >/dev/null 2>&1; then
        wget -qO "$out" "$url"
    else
        echo "fetch-deps: curl or wget is required" >&2
        exit 1
    fi
}

if [ "$FORCE" = 1 ] || [ ! -f "$ROOT/luau/src/CMakeLists.txt" ]; then
    echo "Fetching Luau ${LUAU_VERSION}..."
    fetch "$LUAU_URL" "$TMP/luau.tar.gz"
    rm -rf "$ROOT/luau/src"
    mkdir -p "$ROOT/luau/src"
    tar -xzf "$TMP/luau.tar.gz" -C "$ROOT/luau/src" --strip-components=1
    echo "Unpacked Luau ${LUAU_VERSION} into luau/src/"
else
    echo "Luau already present in luau/src/ (pass --force to re-download)"
fi

if [ "$FORCE" = 1 ] || [ ! -f "$ROOT/lua/src/lapi.c" ]; then
    echo "Fetching Lua ${LUA_VERSION}..."
    fetch "$LUA_URL" "$TMP/lua.tar.gz"
    mkdir -p "$TMP/lua-extract"
    tar -xzf "$TMP/lua.tar.gz" -C "$TMP/lua-extract"
    src_dir=$(find "$TMP/lua-extract" -maxdepth 2 -type f -name lapi.c -exec dirname {} \; | head -n 1)
    [ -n "$src_dir" ] || { echo "fetch-deps: could not locate lapi.c in Lua archive" >&2; exit 1; }
    rm -rf "$ROOT/lua/src"
    mkdir -p "$ROOT/lua/src"
    cp -R "$src_dir"/. "$ROOT/lua/src/"
    echo "Unpacked Lua ${LUA_VERSION} into lua/src/"
else
    echo "Lua already present in lua/src/ (pass --force to re-download)"
fi
