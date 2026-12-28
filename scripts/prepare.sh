#!/bin/sh
# SPDX-License-Identifier: Apache-2.0. Copyright (c) 2026 Erick Jung.
#
# Turnkey benchmark setup: fetches all pinned reference runtimes (Luau, Lua,
# LuaJIT, Blood, FTLC), checks host compilers (cmake, cc, swiftc, python3), builds
# Tork and all C/C++ measurement hosts so `python3 bench.py` and
# `python3 bench.py --aot` work immediately on a fresh clone.
#
# Usage:
#   ./scripts/prepare.sh [--tork-root <path>] [--force]
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
TORK_ROOT="${TORK_ROOT:-$(CDPATH= cd -- "$ROOT/../tork" 2>/dev/null && pwd || echo "$ROOT/../tork")}"
FORCE_FLAG=""

while [ $# -gt 0 ]; do
    case "$1" in
        --tork-root)
            shift
            TORK_ROOT="$1"
            ;;
        --tork-root=*) TORK_ROOT="${1#--tork-root=}" ;;
        --force) FORCE_FLAG="--force" ;;
        -h|--help)
            echo "usage: ./scripts/prepare.sh [--tork-root <path>] [--force]"
            exit 0
            ;;
        *)
            echo "prepare: unknown argument '$1'" >&2
            exit 2
            ;;
    esac
    shift
done

echo "==> Checking host prerequisites"
missing=0
for tool in cmake cc c++ python3; do
    if command -v "$tool" >/dev/null 2>&1; then
        printf "  [ok] %s (%s)\n" "$tool" "$(command -v "$tool")"
    else
        printf "  [missing] %s (required)\n" "$tool" >&2
        missing=1
    fi
done
if command -v swiftc >/dev/null 2>&1; then
    printf "  [ok] swiftc (%s)\n" "$(swiftc --version | head -n 1)"
else
    printf "  [optional] swiftc not found — install Xcode CLT (macOS) or swiftly (Linux) to benchmark Swift\n"
fi
if [ "$missing" = 1 ]; then
    echo "prepare: install missing required tools and re-run." >&2
    exit 1
fi

echo "==> Fetching pinned reference runtimes"
if [ -n "$FORCE_FLAG" ]; then
    sh "$ROOT/scripts/fetch-deps.sh" "$FORCE_FLAG"
else
    sh "$ROOT/scripts/fetch-deps.sh"
fi

echo "==> Building Tork ($TORK_ROOT)"
if [ ! -f "$TORK_ROOT/libtork/include/tork.h" ]; then
    echo "prepare: Tork checkout not found at $TORK_ROOT (pass --tork-root <path>)" >&2
    exit 1
fi
make -C "$TORK_ROOT" all

echo "==> Building benchmark measurement hosts"
if [ -x "$ROOT/ftlc/toolchain/bin/ftlc" ]; then
    printf "  [ok] ftlc (%s)\n" "$("$ROOT/ftlc/toolchain/bin/ftlc" --version 2>&1 | head -n 1)"
elif command -v ftlc >/dev/null 2>&1; then
    printf "  [ok] ftlc (%s)\n" "$(ftlc --version 2>&1 | head -n 1)"
fi
python3 "$ROOT/bench.py" --prepare --tork-root "$TORK_ROOT"

echo ""
echo "Ready! Run benchmarks with:"
echo "  python3 bench.py                 # without AOT: tork, luau and lua"
echo "  python3 bench.py --aot           # AOT / native / JIT suite (tork-aot vs all)"
