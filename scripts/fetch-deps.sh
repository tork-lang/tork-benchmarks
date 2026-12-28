#!/bin/sh
# SPDX-License-Identifier: Apache-2.0. Copyright (c) 2026 Erick Jung.
#
# Fetches pinned third-party reference language sources and prebuilt toolchains
# into gitignored repo-local directories (luau/src, lua/src, luajit/src,
# blood/toolchain, ftlc/toolchain). Never modifies $HOME and never commits fetched files.
#
# Usage:
#   ./scripts/fetch-deps.sh [--force] [--only luau,lua,luajit,blood,ftlc]
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
FORCE=0
ONLY="luau,lua,luajit,blood,ftlc"

while [ $# -gt 0 ]; do
    case "$1" in
        --force) FORCE=1 ;;
        --only)
            shift
            [ $# -gt 0 ] || { echo "fetch-deps: --only requires a comma-separated list" >&2; exit 2; }
            ONLY="$1"
            ;;
        --only=*) ONLY="${1#--only=}" ;;
        -h|--help)
            echo "usage: ./scripts/fetch-deps.sh [--force] [--only luau,lua,luajit,blood,ftlc]"
            exit 0
            ;;
        *)
            echo "fetch-deps: unknown argument '$1'" >&2
            exit 2
            ;;
    esac
    shift
done

want() {
    case ",$ONLY," in
        *",$1,"*) return 0 ;;
        *) return 1 ;;
    esac
}

LUAU_VERSION="0.741"
LUAU_URL="https://github.com/luau-lang/luau/archive/refs/tags/${LUAU_VERSION}.tar.gz"

LUA_VERSION="5.5.1"
LUA_URL="https://www.lua.org/ftp/lua-${LUA_VERSION}.tar.gz"

LUAJIT_COMMIT="b82d612fe6d4d9901e63cb9fb9d7ddd201b03180"
LUAJIT_URL="https://github.com/LuaJIT/LuaJIT/archive/${LUAJIT_COMMIT}.tar.gz"

BLOOD_VERSION="${BLOOD_VERSION:-0.0.24}"
BLOOD_BASE="https://github.com/anomalyco/blood/releases/download/v${BLOOD_VERSION}"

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

sha256_of() {
    if command -v shasum >/dev/null 2>&1; then
        shasum -a 256 "$1" | awk '{print tolower($1)}'
    elif command -v sha256sum >/dev/null 2>&1; then
        sha256sum "$1" | awk '{print tolower($1)}'
    else
        echo "fetch-deps: shasum or sha256sum is required" >&2
        exit 1
    fi
}

if want luau; then
    if [ "$FORCE" = 1 ] || [ ! -f "$ROOT/luau/src/CMakeLists.txt" ]; then
        echo "Fetching Luau ${LUAU_VERSION}..."
        fetch "$LUAU_URL" "$TMP/luau.tar.gz"
        rm -rf "$ROOT/luau/src"
        mkdir -p "$ROOT/luau/src"
        tar -xzf "$TMP/luau.tar.gz" -C "$ROOT/luau/src" --strip-components=1
        echo "Unpacked Luau ${LUAU_VERSION} into luau/src/"
    else
        echo "Luau ${LUAU_VERSION} already present in luau/src/"
    fi
fi

if want lua; then
    if [ "$FORCE" = 1 ] || [ ! -f "$ROOT/lua/src/lapi.c" ]; then
        echo "Fetching Lua ${LUA_VERSION}..."
        fetch "$LUA_URL" "$TMP/lua.tar.gz"
        mkdir -p "$TMP/lua-extract"
        tar -xzf "$TMP/lua.tar.gz" -C "$TMP/lua-extract"
        src_dir=$(find "$TMP/lua-extract" -maxdepth 3 -type f -name lapi.c -exec dirname {} \; | head -n 1)
        [ -n "$src_dir" ] || { echo "fetch-deps: could not locate lapi.c in Lua archive" >&2; exit 1; }
        rm -rf "$ROOT/lua/src"
        mkdir -p "$ROOT/lua/src"
        cp -R "$src_dir"/. "$ROOT/lua/src/"
        echo "Unpacked Lua ${LUA_VERSION} into lua/src/"
    else
        echo "Lua ${LUA_VERSION} already present in lua/src/"
    fi
fi

if want luajit; then
    if [ "$FORCE" = 1 ] || [ ! -f "$ROOT/luajit/src/src/Makefile" ]; then
        echo "Fetching LuaJIT 2.1 (${LUAJIT_COMMIT})..."
        fetch "$LUAJIT_URL" "$TMP/luajit.tar.gz"
        rm -rf "$ROOT/luajit/src"
        mkdir -p "$ROOT/luajit/src"
        tar -xzf "$TMP/luajit.tar.gz" -C "$ROOT/luajit/src" --strip-components=1
        echo "Unpacked LuaJIT 2.1 into luajit/src/"
    else
        echo "LuaJIT 2.1 already present in luajit/src/"
    fi
fi

if want blood; then
    if [ "$FORCE" = 1 ] || [ ! -x "$ROOT/blood/toolchain/blood" ]; then
        plat=$(uname -sm)
        case "$plat" in
            "Darwin arm64") blood_arch="macos-arm64" ;;
            "Linux x86_64") blood_arch="linux-x86_64" ;;
            "Linux aarch64") blood_arch="linux-arm64" ;;
            *)
                echo "Skipping Blood: no prebuilt release archive for $plat (supported: macOS arm64, Linux x86_64/arm64)" >&2
                blood_arch=""
                ;;
        esac
        if [ -n "$blood_arch" ]; then
            asset="blood-${BLOOD_VERSION}-${blood_arch}.tar.gz"
            echo "Fetching Blood v${BLOOD_VERSION} (${blood_arch})..."
            fetch "${BLOOD_BASE}/${asset}" "$TMP/${asset}"
            fetch "${BLOOD_BASE}/SHA256SUMS.txt" "$TMP/SHA256SUMS.txt"
            want_sha=$(awk -v f="$asset" '$2 == f || $2 == "*"f {print tolower($1); exit}' "$TMP/SHA256SUMS.txt")
            got_sha=$(sha256_of "$TMP/${asset}")
            if [ -z "$want_sha" ] || [ "$want_sha" != "$got_sha" ]; then
                echo "fetch-deps: SHA-256 mismatch for ${asset} (want=${want_sha:-missing}, got=${got_sha})" >&2
                exit 1
            fi
            mkdir -p "$TMP/blood-extract"
            tar -xzf "$TMP/${asset}" -C "$TMP/blood-extract"
            bdir=$(find "$TMP/blood-extract" -maxdepth 3 -type f -name blood -exec dirname {} \; | head -n 1)
            [ -n "$bdir" ] || { echo "fetch-deps: could not locate blood binary in ${asset}" >&2; exit 1; }
            rm -rf "$ROOT/blood/toolchain"
            mkdir -p "$ROOT/blood/toolchain"
            cp -R "$bdir"/. "$ROOT/blood/toolchain/"
            chmod +x "$ROOT/blood/toolchain/blood"
            echo "Unpacked Blood v${BLOOD_VERSION} into blood/toolchain/ (SHA-256 verified)"
        fi
    else
        echo "Blood v${BLOOD_VERSION} already present in blood/toolchain/"
    fi
fi

if want ftlc; then
    if [ "$FORCE" = 1 ] || [ ! -x "$ROOT/ftlc/toolchain/bin/ftlc" ]; then
        echo "Fetching FTLC into ftlc/toolchain/..."
        fetch "https://ftlc.sh" "$TMP/ftlc-install.sh"
        rm -rf "$ROOT/ftlc/toolchain"
        mkdir -p "$ROOT/ftlc/toolchain"
        FTLC_INSTALL="$ROOT/ftlc/toolchain" sh "$TMP/ftlc-install.sh"
        if [ ! -x "$ROOT/ftlc/toolchain/bin/ftlc" ]; then
            fbin=$(find "$ROOT/ftlc/toolchain" -maxdepth 3 -type f -name ftlc -perm -111 2>/dev/null | head -n 1 || true)
            if [ -n "$fbin" ]; then
                mkdir -p "$ROOT/ftlc/toolchain/bin"
                ln -sf "$fbin" "$ROOT/ftlc/toolchain/bin/ftlc"
            else
                echo "fetch-deps: ftlc binary not found after install" >&2
                exit 1
            fi
        fi
        echo "Installed FTLC into ftlc/toolchain/bin/ftlc"
    else
        echo "FTLC already present in ftlc/toolchain/bin/ftlc"
    fi
fi
