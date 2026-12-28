#!/usr/bin/env python3
"""Benchmark harness.

    python3 bench.py                 without AOT: Tork, Luau and Lua, interpreted, with and without the sandbox
    python3 bench.py --aot           with AOT: Tork AOT, Luau native, LuaJIT, Swift, Python and Blood
    python3 bench.py --aot-variants  Tork's own AOT builds: default, no loop checks, FTLC
    python3 bench.py --gate          the first one, failing where Tork is worse than Luau
    python3 crosscheck.py            compare the harness with the real commands
    python3 bench.py --prepare       build all measurement hosts and verify available toolchains
    python3 bench.py --save          also save the other languages' baselines
    python3 bench.py --runs 5 fib    quick run of one workload
    python3 bench.py --micro         data-structure micro-benchmarks
    python3 bench.py --front         lexer and parser benchmarks
    python3 bench.py --check         tork check against luau-analyze
    python3 bench.py --lsp           tork lsp against luau-lsp
    python3 bench.py --rerun-noisy   measure the noisy workloads of the last run once more
    python3 report.py --publish      copy the results to data/ and write the results*.md files

Each runtime is a measurement host that speaks the protocol documented in
luau/host.cpp. Each language has its folder: its host, and its workloads as
<lang>/workloads/<name>.<ext>. Adding a language means adding its folder
and a RUNTIMES entry; the report does not change. All generated files go under build/.
"""

import argparse
import ctypes
import json
import os
import platform
import shutil
import statistics
import subprocess
import signal
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
# The suite finds Tork through TORK_ROOT (or --tork-root; sibling ../tork by default).
ROOT = os.path.abspath(os.environ.get("TORK_ROOT") or os.path.join(HERE, "..", "tork"))
OUT = os.path.join(HERE, "build")
BLOOD_BIN = os.environ.get("BLOOD_BIN")
FTLC_BIN = os.environ.get("FTLC_BIN") or os.environ.get("FTLC")
# One folder per language: <lang>/workloads/<name>.<ext>.
WORKLOADS = {n: os.path.join(HERE, n, "workloads") for n in ("luau", "lua", "tork", "luajit", "swift", "python", "blood")}
# Tork is measured against each other language; the languages in
# REPORT_ONLY get verdicts in parentheses that never fail a run.
SUBJECT = "tork"
# Without AOT: every column runs in an interpreter.
VM_RUNTIMES = ["tork", "tork-sandbox", "luau", "luau-sandbox", "lua"]
# --gate: Tork may not be worse than Luau, both sandboxed.
GATE_SUBJECT = "tork-sandbox"
GATE_RUNTIMES = ["tork-sandbox", "luau-sandbox", "lua"]
AOT_WORKLOADS = [
    "fib", "loops", "mandelbrot", "matmul", "nbody", "nbody_struct",
    "particles", "spectralnorm", "fannkuch", "binarytrees",
    "array", "map", "strings", "classes", "sort",
]
# With AOT: each language in its fastest build. "tork" is the interpreter, a
# control: it must give the same times here as in the other suite.
AOT_RUNTIMES = ["tork-aot", "tork-aot-sandbox", "luau-native", "luau-native-sandbox", "luajit", "swift", "python",
                "blood", "tork"]
AOT_VARIANTS = ["tork-aot", "tork-aot-nochecks", "tork-aot-ftlc"]
REPORT_ONLY = {"lua", "tork-aot", "tork-aot-sandbox", "tork-aot-nochecks", "tork-aot-ftlc", "luau-native",
               "luau-native-sandbox", "luajit", "swift", "python", "blood"}
BUILD_JOBS = str(min(4, os.cpu_count() or 4))
BASELINES = {"luau": ("luau-0.741", os.path.join(HERE, "luau", "baseline")),
             "lua": ("lua-5.5.1", os.path.join(HERE, "lua", "baseline"))}

# : a measurement whose run-to-run noise is above its limit is
# invalid. The comparison band is the measured noise, not the limit.
NOISE_LIMIT = 0.05
NOISE_LIMITS = {"gc_pause_max_ns": 0.15, "gc_total_ns": 0.15}


def noise_limit(metric):
    return NOISE_LIMITS.get(metric, NOISE_LIMIT)

MODES = {
    # peak_rss is the whole process, so it is comparable between any two
    # runtimes; the heap metrics exist only where a host counts its allocator.
    "time": ["run_ns", "peak_rss"],
    "mem": ["heap_peak", "alloc_total", "heap_live"],
    "gc": ["gc_pause_max_ns", "gc_total_ns"],
    "compile": ["compile_ns", "compile_peak", "bytecode_size", "load_ns", "load_bytes"],
}
STATE_METRICS = ["state_ns", "state_bytes"]
# How often each compiled runtime builds a workload, to time its compiler.
COMPILE_RUNS = 3
# Memory and GC runs per workload; with --gate they get as many as the time.
MEM_RUNS = 3
# Every language's version of a workload must return the same value. The
# exceptions, each with the largest difference it explains.
CHECKSUM_EXCEPTIONS = {
    ("vectors", "lua"): 1,        # tables of doubles; Tork's and Luau's vectors hold floats
    ("sort", "lua"): 1000,        # exact 64-bit integers give another pseudo-random sequence, of the same length
    ("records", "lua"): 100000,   # prints a whole float as "3.0": 2 characters, 5000 scores, 10 rounds
}


# Columns that cannot run a workload, with the reason; the report says so.
KNOWN_FAILURES = {
    ("spectralnorm", "tork-aot-sandbox"):
        "a Tork bug: with frozen globals the compiled code drops the result of `Math.sqrt` in a call's last argument",
}


def rotated(items, i):
    """items starting at the i-th: each runtime takes every place in turn."""
    items = list(items)
    k = i % len(items) if items else 0
    return items[k:] + items[:k]



def build_luau():
    build = os.path.join(OUT, "luau")
    src = os.path.join(HERE, "luau")
    if not os.path.exists(os.path.join(build, "CMakeCache.txt")):
        run(["cmake", "-S", src, "-B", build, "-DCMAKE_BUILD_TYPE=Release"])
    run(["cmake", "--build", build, "--config", "Release", "-j", BUILD_JOBS])
    exe = "luau_host.exe" if os.name == "nt" else "luau_host"
    for candidate in (os.path.join(build, exe), os.path.join(build, "Release", exe)):
        if os.path.exists(candidate):
            return candidate
    sys.exit("luau_host was not built")


def luau_size():
    """Machine-code size of Luau's VM, and of VM plus compiler (with Ast)."""
    libs = {}
    for dirpath, _, files in os.walk(os.path.join(OUT, "luau", "luau")):
        for f in files:
            for name in ("Luau.VM", "Luau.Compiler", "Luau.Ast"):
                if f in ("lib%s.a" % name, "%s.lib" % name):
                    libs[name] = os.path.join(dirpath, f)
    vm = text_size(libs.get("Luau.VM"))
    full = sum(text_size(libs.get(n)) or 0 for n in ("Luau.VM", "Luau.Compiler", "Luau.Ast"))
    return {"size_runtime": vm, "size_runtime_compiler": full if vm else None}


def build_lua():
    """Lua 5.5.1 from lua/src, its command and the measurement hosts."""
    build = os.path.join(OUT, "lua")
    if not os.path.exists(os.path.join(build, "CMakeCache.txt")):
        run(["cmake", "-S", os.path.join(HERE, "lua"), "-B", build, "-DCMAKE_BUILD_TYPE=Release"])
    run(["cmake", "--build", build, "--config", "Release", "-j", BUILD_JOBS])
    exe = os.path.join(build, "lua_host")
    if not os.path.exists(exe):
        sys.exit("lua_host was not built")
    return exe


def lua_size():
    """Machine-code size of Lua's library without its compiler (lexer,
    parser and code generator) and with it."""
    lib = os.path.join(OUT, "lua", "liblua.a")
    if not os.path.exists(lib) or os.name == "nt":
        return {"size_runtime": None, "size_runtime_compiler": None}
    out = subprocess.run(["size", lib], capture_output=True, text=True).stdout
    runtime = compiler = 0
    for line in out.splitlines()[1:]:
        cols = line.split()
        if not cols or not cols[0].isdigit():
            continue
        member = line[line.rfind("(") + 1:line.rfind(")")]
        if member.split(".")[0] in ("llex", "lparser", "lcode"):
            compiler += int(cols[0])
        else:
            runtime += int(cols[0])
    return {"size_runtime": runtime, "size_runtime_compiler": runtime + compiler}


def text_size(path):
    """Sum of the text column reported by `size` for an archive, or None."""
    if not path or os.name == "nt":
        return None
    try:
        out = subprocess.run(["size", path], capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    total = 0
    for line in out.splitlines()[1:]:
        first = line.split()[0] if line.split() else ""
        if first.isdigit():
            total += int(first)
    return total


def require_tork_root():
    if not os.path.isfile(os.path.join(ROOT, "libtork", "include", "tork.h")):
        sys.exit("Tork checkout not found at %s (set TORK_ROOT or --tork-root to a tork-lang/tork checkout)" % ROOT)


def build_luau_native():
    build_luau()
    build = os.path.join(OUT, "luau")
    exe = "luau_native_host.exe" if os.name == "nt" else "luau_native_host"
    for candidate in (os.path.join(build, exe), os.path.join(build, "Release", exe)):
        if os.path.exists(candidate):
            return candidate
    sys.exit("luau_native_host was not built")


def luau_native_size():
    """Machine-code size of Luau's VM + CodeGen, and with Compiler + Ast."""
    libs = {}
    for dirpath, _, files in os.walk(os.path.join(OUT, "luau", "luau")):
        for f in files:
            for name in ("Luau.VM", "Luau.CodeGen", "Luau.Compiler", "Luau.Ast"):
                if f in ("lib%s.a" % name, "%s.lib" % name):
                    libs[name] = os.path.join(dirpath, f)
    vm = text_size(libs.get("Luau.VM"))
    cg = text_size(libs.get("Luau.CodeGen"))
    rt = (vm + cg) if (vm is not None and cg is not None) else vm
    full = sum(text_size(libs.get(n)) or 0 for n in ("Luau.VM", "Luau.CodeGen", "Luau.Compiler", "Luau.Ast"))
    return {"size_runtime": rt, "size_runtime_compiler": full if rt else None}


def cc_opt_flags():
    mach = platform.machine().lower()
    if platform.system() == "Darwin" and mach in ("arm64", "aarch64"):
        return ["-O3", "-mcpu=native"]
    if mach in ("x86_64", "amd64", "aarch64", "arm64"):
        return ["-O3", "-march=native"]
    return ["-O3"]


def build_luajit():
    """LuaJIT 2.1 from luajit/src, linked statically into build/luajit/luajit_host."""
    src = os.path.join(HERE, "luajit", "src", "src")
    if not os.path.isfile(os.path.join(src, "Makefile")):
        sys.exit("LuaJIT source not found at %s (run ./scripts/fetch-deps.sh)" % src)
    build = os.path.join(OUT, "luajit")
    os.makedirs(build, exist_ok=True)
    lib = os.path.join(src, "libluajit.a")
    host_c = os.path.join(HERE, "luajit", "host.c")
    exe = os.path.join(build, "luajit_host")
    if not os.path.exists(lib):
        env = os.environ.copy()
        if platform.system() == "Darwin":
            env.setdefault("MACOSX_DEPLOYMENT_TARGET", "15.0")
        cmd = [
            "make", "-C", src, "-j", BUILD_JOBS,
            "BUILDMODE=static", "XCFLAGS=-DLUAJIT_ENABLE_LUA52COMPAT", "libluajit.a",
        ]
        print("+ " + " ".join(cmd), file=sys.stderr)
        p = build_cmd(cmd, env=env)
        if p.returncode != 0:
            sys.exit("LuaJIT build failed: %s" % (p.stderr or p.stdout).strip())
    if not os.path.exists(exe) or os.path.getmtime(host_c) > os.path.getmtime(exe) or os.path.getmtime(lib) > os.path.getmtime(exe):
        cc = os.environ.get("CC", "cc")
        cmd = [cc, "-std=c99"] + cc_opt_flags() + ["-I" + src, host_c, lib, "-lm"]
        if platform.system() != "Darwin":
            cmd += ["-ldl"]
        cmd += ["-o", exe]
        run(cmd)
    return exe


def luajit_size():
    lib = os.path.join(HERE, "luajit", "src", "src", "libluajit.a")
    sz = text_size(lib) if os.path.exists(lib) else None
    return {"size_runtime": sz, "size_runtime_compiler": sz}


# What `tork build --aot -O 2` passes to cc for the generated C; libtork and
# the batteries are built with -O2, as in its release runtime kit.
AOT_CFLAGS = ["-O3"]
if platform.machine().lower() in ("arm64", "aarch64"):
    AOT_CFLAGS.append("-mno-outline")


def tork_aot_artifacts():
    """Returns (tork_cli, aot_host_o, include_flags, lib_paths) for compiling Tork AOT workloads."""
    require_tork_root()
    mk = os.path.join(ROOT, "build", "make")
    tork_cli = os.path.join(mk, "toolchain", "tork")
    lib_aot = os.path.join(mk, "aot", "libtork_aot.a")
    lib_tork = os.path.join(mk, "libtork", "libtork.a")
    run(["make", "-C", ROOT, "all"])  # rebuilds only what changed
    inc = [
        "-I" + os.path.join(ROOT, "libtork", "include"),
        "-I" + os.path.join(ROOT, "libtork", "src", "vm"),
        "-I" + os.path.join(ROOT, "libtork", "src", "bytecode"),
    ]
    bat_names = ("math", "foundation", "concurrency", "logging", "io", "system", "inspect", "testing")
    libs = [lib_aot]
    for b in bat_names:
        inc.append("-I" + os.path.join(ROOT, "batteries", b, "include"))
        a = os.path.join(mk, "batteries", "libtork_%s.a" % b)
        if os.path.exists(a):
            libs.append(a)
    libs.append(lib_tork)
    aot_dir = os.path.join(OUT, "tork-aot")
    os.makedirs(aot_dir, exist_ok=True)
    host_c = os.path.join(HERE, "tork", "aot_host.c")
    host_o = os.path.join(aot_dir, "aot_host.o")
    if not os.path.exists(host_o) or os.path.getmtime(host_c) > os.path.getmtime(host_o):
        cc = os.environ.get("CC", "cc")
        run([cc, "-std=c99"] + AOT_CFLAGS + inc + ["-c", host_c, "-o", host_o])
    return tork_cli, host_o, inc, libs


def build_tork_aot():
    return tork_aot_artifacts()


def tork_aot_size():
    mk = os.path.join(ROOT, "build", "make")
    aot = text_size(os.path.join(mk, "aot", "libtork_aot.a"))
    lib = os.path.join(mk, "libtork", "libtork.a")
    if not os.path.exists(lib) or os.name == "nt":
        return {"size_runtime": aot, "size_runtime_compiler": None}
    out = subprocess.run(["size", lib], capture_output=True, text=True).stdout
    runtime = compiler = 0
    for line in out.splitlines()[1:]:
        cols = line.split()
        if not cols or not cols[0].isdigit():
            continue
        member = line[line.rfind("(") + 1:line.rfind(")")]
        if member.startswith("tkc_"):
            compiler += int(cols[0])
        else:
            runtime += int(cols[0])
    rt = runtime + (aot or 0)
    return {"size_runtime": rt, "size_runtime_compiler": rt + compiler}


def compile_tork_aot(host_info, w, path, level, flags=(), folder="tork-aot"):
    tork_cli, host_o, inc, libs = host_info
    wdir = os.path.join(OUT, folder, "%s_O%s" % (w, level))
    os.makedirs(wdir, exist_ok=True)
    exe = os.path.join(wdir, w)
    cc = os.environ.get("CC", "cc")
    t0 = time.perf_counter_ns()
    p1 = build_cmd([tork_cli, "build", "--aot", "-O", str(level), *flags, "--emit-c", wdir, path])
    if p1.returncode != 0:
        sys.exit("tork-aot emit-c failed for %s: %s" % (w, (p1.stderr or p1.stdout).strip()))
    c_files = sorted(os.path.join(wdir, f) for f in os.listdir(wdir) if f.startswith("mod_") and f.endswith(".c"))
    if not c_files:
        sys.exit("tork-aot produced no mod_*.c for %s in %s" % (w, wdir))
    cmd = [cc, "-std=c99"] + AOT_CFLAGS + ["-I" + wdir] + inc + [host_o] + c_files + libs + ["-lm", "-lpthread", "-o", exe]
    p2 = build_cmd(cmd)
    if p2.returncode != 0:
        sys.exit("tork-aot cc failed for %s: %s" % (w, (p2.stderr or p2.stdout).strip()))
    compile_ns = time.perf_counter_ns() - t0
    return {
        "exe": exe,
        "compile": {
            "compile_ns": compile_ns,
            "compile_peak": None,
            "bytecode_size": text_size(exe),
            "load_ns": None,
            "load_bytes": None,
        },
        "has_state": True,
    }


def compile_tork_aot_nochecks(host_info, w, path, level):
    """tork-aot without the interrupt checks in loops."""
    return compile_tork_aot(host_info, w, path, level, ["--interrupts=off"], "tork-aot-nochecks")


def resolve_ftlc():
    cands = []
    if FTLC_BIN:
        cands.append(FTLC_BIN)
    cands.append(os.path.join(HERE, "ftlc", "toolchain", "bin", "ftlc"))
    w = shutil.which("ftlc")
    if w:
        cands.append(w)
    cands.append(os.path.expanduser("~/.ftlc/bin/ftlc"))
    for p in cands:
        if p and os.path.isfile(p) and os.access(p, os.X_OK):
            return p
    return None


def build_tork_aot_ftlc():
    """Precompiles Tork AOT runtime objects with FTLC once so per-workload builds match tork-aot."""
    require_tork_root()
    ftlc = resolve_ftlc()
    if not ftlc:
        sys.exit("ftlc not found (run ./scripts/fetch-deps.sh --only ftlc or pass --ftlc-bin)")
    mk = os.path.join(ROOT, "build", "make")
    tork_cli = os.path.join(mk, "toolchain", "tork")
    stdlib_c = os.path.join(mk, "libtork", "stdlib_table.c")
    run(["make", "-C", ROOT, "all"])  # rebuilds only what changed
    inc = [
        "-I" + os.path.join(ROOT, "libtork", "include"),
        "-I" + os.path.join(ROOT, "libtork", "src", "vm"),
        "-I" + os.path.join(ROOT, "libtork", "src", "bytecode"),
        "-I" + os.path.join(ROOT, "toolchain", "aot", "runtime"),
    ]
    bat_names = ("math", "foundation", "concurrency", "logging")
    for b in bat_names:
        inc.append("-I" + os.path.join(ROOT, "batteries", b, "include"))

    obj_dir = os.path.join(OUT, "tork-aot-ftlc", "objs")
    os.makedirs(obj_dir, exist_ok=True)

    # Collect runtime C sources (identical coverage to tork-aot: host + rt + libtork + 4 batteries).
    plain_srcs = [
        os.path.join(HERE, "tork", "aot_host.c"),
        os.path.join(ROOT, "toolchain", "aot", "runtime", "tork_aot_rt.c"),
        stdlib_c,
    ]
    for sub in (
        os.path.join(ROOT, "libtork", "src", "vm"),
        os.path.join(ROOT, "libtork", "src", "lib"),
        os.path.join(ROOT, "libtork", "src", "compiler"),
    ):
        for fn in sorted(os.listdir(sub)):
            if fn.endswith(".c"):
                plain_srcs.append(os.path.join(sub, fn))
    for b in bat_names:
        ndir = os.path.join(ROOT, "batteries", b, "native")
        if os.path.isdir(ndir):
            for fn in sorted(os.listdir(ndir)):
                if fn.endswith(".c"):
                    plain_srcs.append(os.path.join(ndir, fn))

    emb_srcs = []
    for b in bat_names:
        ec = os.path.join(mk, "batteries", b, "embedded.c")
        if os.path.exists(ec):
            emb_srcs.append((b, ec))

    # Track newest mtime of sources, tork_aot.h, and ftlc binary itself.
    dep_mtime = max(
        [os.path.getmtime(__file__), os.path.getmtime(ftlc),
         os.path.getmtime(os.path.join(ROOT, "toolchain", "aot", "runtime", "tork_aot.h"))]
        + [os.path.getmtime(s) for s in plain_srcs]
        + [os.path.getmtime(ec) for _, ec in emb_srcs]
    )
    plain_objs = [os.path.join(obj_dir, os.path.splitext(os.path.basename(s))[0] + ".o") for s in plain_srcs]
    emb_objs = [os.path.join(obj_dir, "embedded_%s.o" % b) for b, _ in emb_srcs]
    all_objs = plain_objs + emb_objs

    need_rebuild = any((not os.path.exists(o)) or os.path.getmtime(o) < dep_mtime for o in all_objs)
    if need_rebuild:
        for o in all_objs:
            if os.path.exists(o):
                os.remove(o)
        cmd = [ftlc, "-std=c99", "-O3", "-c"] + inc + plain_srcs
        print("+ " + " ".join(cmd[:6]) + " ... (%d runtime .c files)" % len(plain_srcs), file=sys.stderr)
        p = build_cmd(cmd, cwd=obj_dir)
        if p.returncode != 0:
            sys.exit("tork-aot-ftlc runtime build failed: %s" % (p.stderr or p.stdout).strip())
        for (b, ec), eo in zip(emb_srcs, emb_objs):
            p = build_cmd([ftlc, "-std=c99", "-O3", "-c"] + inc + [ec, "-o", eo])
            if p.returncode != 0:
                sys.exit("tork-aot-ftlc embedded %s build failed: %s" % (b, (p.stderr or p.stdout).strip()))
    return tork_cli, ftlc, inc, all_objs


def compile_tork_aot_ftlc(host_info, w, path, level):
    tork_cli, ftlc, inc, objs = host_info
    wdir = os.path.join(OUT, "tork-aot-ftlc", "%s_O%s" % (w, level))
    os.makedirs(wdir, exist_ok=True)
    exe = os.path.join(wdir, w)
    t0 = time.perf_counter_ns()
    p1 = build_cmd([tork_cli, "build", "--aot", "-O", str(level), "--emit-c", wdir, path])
    if p1.returncode != 0:
        sys.exit("tork-aot-ftlc emit-c failed for %s: %s" % (w, (p1.stderr or p1.stdout).strip()))
    c_files = sorted(os.path.join(wdir, f) for f in os.listdir(wdir) if f.startswith("mod_") and f.endswith(".c"))
    if not c_files:
        sys.exit("tork-aot-ftlc produced no mod_*.c for %s in %s" % (w, wdir))
    cmd = [ftlc, "-std=c99", "-O3", "-I" + wdir] + inc + c_files + objs + ["-lm", "-lpthread", "-o", exe]
    p2 = build_cmd(cmd)
    if p2.returncode != 0:
        sys.exit("tork-aot-ftlc compile failed for %s: %s" % (w, (p2.stderr or p2.stdout).strip()))
    compile_ns = time.perf_counter_ns() - t0
    return {
        "exe": exe,
        "compile": {
            "compile_ns": compile_ns,
            "compile_peak": None,
            "bytecode_size": text_size(exe),
            "load_ns": None,
            "load_bytes": None,
        },
        "has_state": True,
    }


def resolve_swiftc():
    return shutil.which("swiftc")


def build_swift():
    swiftc = resolve_swiftc()
    if not swiftc:
        sys.exit("swiftc not found in PATH")
    os.makedirs(os.path.join(OUT, "swift", "bin"), exist_ok=True)
    os.makedirs(os.path.join(OUT, "swift", "module-cache"), exist_ok=True)
    os.makedirs(os.path.join(OUT, "tmp"), exist_ok=True)
    return swiftc


def compile_swift(swiftc, w, path, _level):
    exe = os.path.join(OUT, "swift", "bin", w)
    harness = os.path.join(HERE, "swift", "harness.swift")
    mcache = os.path.realpath(os.path.join(OUT, "swift", "module-cache"))
    tmpdir = os.path.realpath(os.path.join(OUT, "tmp"))
    env = os.environ.copy()
    env["TMPDIR"] = tmpdir
    t0 = time.perf_counter_ns()
    p = build_cmd(
        [swiftc, "-O", "-whole-module-optimization", "-parse-as-library", "-module-cache-path", mcache, harness, path, "-o", exe],
        env=env,
    )
    if p.returncode != 0:
        sys.exit("swiftc failed for %s: %s" % (w, (p.stderr or p.stdout).strip()))
    compile_ns = time.perf_counter_ns() - t0
    return {
        "exe": exe,
        "compile": {
            "compile_ns": compile_ns,
            "compile_peak": None,
            "bytecode_size": text_size(exe),
            "load_ns": None,
            "load_bytes": None,
        },
        "has_state": False,
    }


def build_python():
    return [sys.executable, "-O", os.path.join(HERE, "python", "host.py")]


def resolve_blood():
    for candidate in (BLOOD_BIN, os.environ.get("BLOOD_BIN"),
                      os.path.join(HERE, "blood", "toolchain", "blood"),
                      shutil.which("blood")):
        if candidate and os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return os.path.realpath(candidate)
    return None


def build_blood():
    exe = resolve_blood()
    if not exe:
        sys.exit("blood compiler not found (run ./scripts/fetch-deps.sh or pass --blood-bin)")
    os.makedirs(os.path.join(OUT, "blood", "bin"), exist_ok=True)
    os.makedirs(os.path.join(OUT, "blood", "cache"), exist_ok=True)
    os.makedirs(os.path.join(OUT, "tmp"), exist_ok=True)
    return exe


def compile_blood(blood_bin, w, _path, _level):
    exe = os.path.realpath(os.path.join(OUT, "blood", "bin", w))
    # A new database for each build: with a used one Blood returns its cached
    # result, and compile_ns would not measure the compiler.
    db = os.path.realpath(os.path.join(OUT, "blood", "db-bench"))
    shutil.rmtree(db, ignore_errors=True)
    cache = os.path.realpath(os.path.join(OUT, "blood", "cache"))
    tmpdir = os.path.realpath(os.path.join(OUT, "tmp"))
    env = os.environ.copy()
    env["XDG_CACHE_HOME"] = cache
    env["TMPDIR"] = tmpdir
    env["BLOOD_CPU"] = "native"
    t0 = time.perf_counter_ns()
    p = build_cmd(
        [blood_bin, "--db", db, "build", "bench.%s.main" % w, "--release", "--opt", "3", "--lto", "thin", "-o", exe],
        cwd=os.path.join(HERE, "blood"), env=env,
    )
    if p.returncode != 0:
        sys.exit("blood build failed for %s: %s" % (w, (p.stderr or p.stdout).strip()))
    compile_ns = time.perf_counter_ns() - t0
    return {
        "exe": exe,
        "compile": {
            "compile_ns": compile_ns,
            "compile_peak": None,
            "bytecode_size": text_size(exe),
            "load_ns": None,
            "load_bytes": None,
        },
        "has_state": False,
    }


def no_size():
    return {"size_runtime": None, "size_runtime_compiler": None}


def build_tork():
    """Builds Tork's measurement hosts; returns the micro-benchmark host."""
    require_tork_root()
    build = os.path.join(OUT, "tork")
    src = os.path.join(HERE, "tork")
    if not os.path.exists(os.path.join(build, "CMakeCache.txt")):
        run(["cmake", "-S", src, "-B", build, "-DCMAKE_BUILD_TYPE=Release", "-DTORK_ROOT=" + ROOT])
    run(["cmake", "--build", build, "--config", "Release", "-j", BUILD_JOBS])
    return os.path.join(build, "tork_micro")


def build_tork_host():
    build_tork()
    return os.path.join(OUT, "tork", "tork_host")


def tork_size():
    """Machine-code size of libtork without the compiler, and with it: the
    text column of `size` for the members of the hosts' static library, as
    luau_size measures Luau's archives."""
    lib = None
    for dirpath, _, files in os.walk(os.path.join(OUT, "tork")):
        for f in files:
            if f in ("libtork_all.a", "tork_all.lib"):
                lib = os.path.join(dirpath, f)
    if not lib or os.name == "nt":
        return {"size_runtime": None, "size_runtime_compiler": None}
    out = subprocess.run(["size", lib], capture_output=True, text=True).stdout
    runtime = compiler = 0
    for line in out.splitlines()[1:]:
        cols = line.split()
        if not cols or not cols[0].isdigit():
            continue
        member = line[line.rfind("(") + 1:line.rfind(")")]
        if member.startswith("tkc_"):
            compiler += int(cols[0])
        else:
            runtime += int(cols[0])
    return {"size_runtime": runtime, "size_runtime_compiler": runtime + compiler}


def front(runs):
    """Tork's lexer, and its parser with name resolution, against Luau's
    lexer and parser and Lua's lexer and parser (which also generates code,
    in one pass) on equivalent generated programs (frontgen.py). Runs
    alternate between the runtimes."""
    srcdir = os.path.join(OUT, "front")
    run([sys.executable, os.path.join(HERE, "frontgen.py"), srcdir])
    build_tork()
    luau = os.path.join(os.path.dirname(build_luau()), "luau_front")
    lua = os.path.join(os.path.dirname(build_lua()), "lua_front")
    hosts = {"luau": [luau, os.path.join(srcdir, "front.luau")],
             "lua": [lua, os.path.join(srcdir, "front.lua")],
             "tork": [os.path.join(OUT, "tork", "tork_front"), os.path.join(srcdir, "front.tork")]}
    samples = {n: {} for n in hosts}
    for i in range(runs):
        print("front run %d/%d" % (i + 1, runs), file=sys.stderr)
        for name, (exe, src) in rotated(hosts.items(), i):
            r = measure(exe, [src, "5"])
            for k in ("bytes", "tokens", "peak_rss"):
                r.pop(k)
            for k, v in r.items():
                samples[name].setdefault(k, []).append(v)
    return compare(samples, "front.json")


def write_results(name, data, **extra):
    with open(os.path.join(OUT, name), "w") as f:
        json.dump({"meta": dict(metadata(), **extra), "runtimes": data}, f, indent=1)
        f.write("\n")


def output_of(cmd):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True)
    except OSError:
        return None
    text = (p.stdout or p.stderr).strip()
    return text.splitlines()[0].strip() if p.returncode == 0 and text else None


def metadata():
    """Where and with what the results were measured."""
    def git(*args):
        return output_of(["git", "-C", ROOT, *args])
    version = None
    for line in open(os.path.join(ROOT, "libtork", "include", "tork.h")):
        if line.startswith("#define TORK_VERSION "):
            version = line.split('"')[1]
    ftlc, blood = resolve_ftlc(), resolve_blood()
    return {
        "date": time.strftime("%Y-%m-%d"),
        "cpu": cpu_model(),
        "machine": "%s-%s" % (platform.system().lower(), platform.machine().lower()),
        "os": "%s %s" % (platform.system(), platform.release()),
        "load_average": [round(x, 2) for x in os.getloadavg()] if hasattr(os, "getloadavg") else None,
        "tork_commit": git("rev-parse", "--short", "HEAD"),
        "tork_modified": bool(git("status", "--porcelain")),
        "versions": {
            "tork": version, "luau": "0.741", "lua": "5.5.1", "luajit": "2.1", "python": platform.python_version(),
            "cc": output_of([os.environ.get("CC", "cc"), "--version"]),
            "swift": output_of(["swiftc", "--version"]),
            "ftlc": output_of([ftlc, "--version"]) if ftlc else None,
            "blood": output_of([blood, "--version"]) if blood else None,
        },
    }


def compare(samples, out, ref_name="luau", other=SUBJECT):
    """Writes the summaries to build/bench/<out> and prints other's metrics
    against ref_name's and those of any further runtime in samples (each
    with its verdict); returns True when a gated metric is worse or too
    noisy. Runtimes in REPORT_ONLY get verdicts in parentheses."""
    data = {n: {k: summarize(v) for k, v in m.items()} for n, m in samples.items()}
    write_results(out, data)
    refs = [ref_name] + [n for n in data if n not in (ref_name, other)]
    header = ["metric", other, "noise"]
    for r in refs:
        header += [r, "noise", "verdict"]
    rows, bad = [], False
    for k, t in data[other].items():
        row = [k, "%.4g" % t["median"], "%.2f%%" % (100 * t["noise"])]
        for r in refs:
            ref = data[r].get(k)
            if ref is None:
                row += ["-", "", ""]
                continue
            v = verdict(k, ref, t)
            if r in REPORT_ONLY:
                v = "(%s)" % v
            else:
                bad = bad or v in ("WORSE", "NOISY")
            row += ["%.4g" % ref["median"], "%.2f%%" % (100 * ref["noise"]), v]
        rows.append(row)
    widths = [max(len(str(x)) for x in col) for col in zip(header, *rows)]
    print("  ".join(h.ljust(w) for h, w in zip(header, widths)))
    print("-" * (sum(widths) + 2 * (len(widths) - 1)))
    for row in rows:
        print("  ".join(str(x).ljust(w) for x, w in zip(row, widths)))
    return bad


def write_modules(base, n=30):
    """: the same tree of n modules in Tork and in Luau, each
    requiring the next two and exporting a constant and three functions,
    and a main file using the first."""
    for ext in ("tork", "luau", "lua"):
        d = os.path.join(base, ext)
        os.makedirs(d, exist_ok=True)
        for i in range(1, n + 1):
            deps = [j for j in (i + 1, i + 2) if j <= n]
            with open(os.path.join(d, "m%d.%s" % (i, ext)), "w") as f:
                if ext == "tork":
                    for j in deps:
                        f.write('import "./m%d" as M%d\n' % (j, j))
                    f.write("public let id = %d\n" % i)
                    f.write("public func add(_ x: Double) -> Double { x + id }\n")
                    f.write("public func scale(_ x: Double) -> Double { x * %d }\n" % i)
                    calls = " + ".join(["M%d.add(x)" % j for j in deps]) or "0"
                    f.write("public func sum(_ x: Double) -> Double { add(x) + %s }\n" % calls)
                else:
                    for j in deps:
                        # Lua's require takes module names, found through package.path.
                        f.write('local M%d = require("%sm%d")\n' % (j, "./" if ext == "luau" else "", j))
                    f.write("local M = {}\nM.id = %d\n" % i)
                    f.write("function M.add(x) return x + M.id end\n")
                    f.write("function M.scale(x) return x * %d end\n" % i)
                    calls = " + ".join(["M%d.add(x)" % j for j in deps]) or "0"
                    f.write("function M.sum(x) return M.add(x) + %s end\nreturn M\n" % calls)
        with open(os.path.join(d, "main.%s" % ext), "w") as f:
            if ext == "tork":
                f.write('import "./m1" as M1\nprint(M1.sum(1))\n')
            elif ext == "luau":
                f.write('local M1 = require("./m1")\nprint(M1.sum(1))\n')
            else:
                f.write('package.path = "%s/?.lua"\nlocal M1 = require("m1")\nprint(M1.sum(1))\n' % d)
    return {e: os.path.join(base, e, "main." + e) for e in ("tork", "luau", "lua")}


def embed(runs):
    """A call from C into a script and back into C (each host's roundtrip
    mode), userdata fields read through the direct-access API (udfield; Lua
    through its __index C function), file I/O through System against an
    equivalent C binding in Luau and Lua's io library (fileio), and running a
    hello-world file and a program of 30 modules with each command-line tool,
    measured end to end."""
    import time
    build_tork()
    run(["make", "-C", ROOT, "all"])
    luau_dir = os.path.dirname(build_luau())
    tork_cli = os.path.join(ROOT, "build", "make", "toolchain", "tork")
    luau_cli = os.path.join(luau_dir, "luau", "luau")
    lua_dir = os.path.dirname(build_lua())
    lua_cli = os.path.join(lua_dir, "lua")
    hello = os.path.join(OUT, "hello")
    os.makedirs(hello, exist_ok=True)
    for ext in ("tork", "luau", "lua"):
        with open(os.path.join(hello, "hello." + ext), "w") as f:
            f.write('print("hello")\n')
    mains = write_modules(os.path.join(OUT, "modules"))
    hosts = {"luau": (os.path.join(luau_dir, "luau_host"), [luau_cli, os.path.join(hello, "hello.luau")],
                      [luau_cli, mains["luau"]]),
             "lua": (os.path.join(lua_dir, "lua_host"), [lua_cli, os.path.join(hello, "hello.lua")],
                     [lua_cli, mains["lua"]]),
             "tork": (os.path.join(OUT, "tork", "tork_host"), [tork_cli, "run", os.path.join(hello, "hello.tork")],
                      [tork_cli, "run", mains["tork"]])}
    # File I/O: each runtime in its own directory, and the order alternates
    # between runs, since a run pays for the disk write-back of the one
    # before it.
    for n in ("luau", "lua", "tork"):
        os.makedirs(os.path.join(OUT, "io", n), exist_ok=True)
    fileio = {"luau": [os.path.join(luau_dir, "luau_host"), "fileio", os.path.join(HERE, "luau", "io", "fileio.luau"),
                       os.path.join(OUT, "io", "luau")],
              "lua": [os.path.join(lua_dir, "lua_host"), "fileio", os.path.join(HERE, "lua", "io", "fileio.lua"),
                      os.path.join(OUT, "io", "lua")],
              "tork": [tork_cli, "run", os.path.join(HERE, "tork", "io", "fileio.tork"), os.path.join(OUT, "io", "tork")]}
    samples = {n: {"roundtrip_ns": [], "udfield_ns": [], "hello_ns": [], "modules_ns": [], "fileio_ns": []} for n in hosts}
    for i in range(runs):
        print("embed run %d/%d" % (i + 1, runs), file=sys.stderr)
        for name, (host, cli, mods) in rotated(hosts.items(), i):
            samples[name]["roundtrip_ns"].append(measure(host, ["roundtrip"])["roundtrip_ns"])
            samples[name]["udfield_ns"].append(measure(host, ["udfield"])["udfield_ns"])
            # Process start-up is noisy; the fastest of 20 starts is stable.
            for metric, cmd in (("hello_ns", cli), ("modules_ns", mods)):
                times = []
                for _ in range(20):
                    t0 = time.perf_counter_ns()
                    subprocess.run(cmd, stdout=subprocess.DEVNULL, check=True)
                    times.append(time.perf_counter_ns() - t0)
                samples[name][metric].append(min(times))
        for name in rotated(["luau", "lua", "tork"], i):
            samples[name]["fileio_ns"].append(measure(fileio[name][0], fileio[name][1:])["fileio_ns"])
    return compare(samples, "embed.json")


def spawn_measure(cmd):
    """Runs cmd and returns its wall time in nanoseconds and its peak
    resident memory in bytes (macOS reports bytes, Linux kilobytes)."""
    import time
    t0 = time.perf_counter_ns()
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with Guard(proc, TIME_LIMIT) as guard:
        _, status, ru = os.wait4(proc.pid, 0)
        t = time.perf_counter_ns() - t0
    if guard.why:
        sys.exit("%s: stopped, it %s" % (" ".join(cmd), guard.why))
    if os.waitstatus_to_exitcode(status) != 0:
        sys.exit("%s failed" % " ".join(cmd))
    peak = ru.ru_maxrss if platform.system() == "Darwin" else ru.ru_maxrss * 1024
    return t, peak


LUAU_LSP_VERSION = "1.70.1"


def fetch_luau_lsp():
    """The pinned luau-lsp release, downloaded once into
    build/bench/luau-lsp."""
    d = os.path.join(OUT, "luau-lsp", LUAU_LSP_VERSION)
    exe = os.path.join(d, "luau-lsp")
    if os.path.exists(exe):
        return exe
    os.makedirs(d, exist_ok=True)
    asset = {"Darwin": "luau-lsp-macos.zip"}.get(platform.system())
    if asset is None:
        asset = "luau-lsp-linux-%s.zip" % ("arm64" if platform.machine() in ("arm64", "aarch64") else "x86_64")
    url = "https://github.com/JohnnyMorganz/luau-lsp/releases/download/%s/%s" % (LUAU_LSP_VERSION, asset)
    run(["curl", "-sSL", "-o", os.path.join(d, asset), url])
    run(["unzip", "-o", "-q", os.path.join(d, asset), "-d", d])
    return exe


class LspClient:
    """A language client on a server's standard input and output; answers
    the server's own requests (workspace/configuration with config)."""

    def __init__(self, cmd, cwd, config):
        import queue
        import threading
        self.proc = subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL)
        self.guard = Guard(self.proc, BUILD_TIME_LIMIT)
        self.guard.__enter__()
        self.queue = queue.Queue()
        self.config = config
        self.id = 0
        threading.Thread(target=self.reader, daemon=True).start()

    def reader(self):
        f = self.proc.stdout
        while True:
            line = f.readline()
            if not line:
                self.queue.put(None)
                return
            n = 0
            while line not in (b"\r\n", b"\n", b""):
                if line.lower().startswith(b"content-length:"):
                    n = int(line.split(b":")[1])
                line = f.readline()
            self.queue.put(json.loads(f.read(n)))

    def send(self, msg):
        b = json.dumps(msg).encode()
        self.proc.stdin.write(b"Content-Length: %d\r\n\r\n" % len(b) + b)
        self.proc.stdin.flush()

    def notify(self, method, params):
        self.send({"jsonrpc": "2.0", "method": method, "params": params})

    def request(self, method, params):
        self.id += 1
        rid = self.id
        self.send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
        while True:
            msg = self.queue.get(timeout=300)
            if msg is None:
                sys.exit("the language server %s" % (self.guard.why or "exited"))
            if "method" in msg and "id" in msg:
                result = None
                if msg["method"] == "workspace/configuration":
                    result = [self.config for _ in msg["params"]["items"]]
                self.send({"jsonrpc": "2.0", "id": msg["id"], "result": result})
            elif msg.get("id") == rid:
                return msg

    def close(self):
        self.request("shutdown", None)
        self.notify("exit", None)
        _, _, ru = os.wait4(self.proc.pid, 0)
        self.guard.__exit__(None)
        return ru.ru_maxrss if platform.system() == "Darwin" else ru.ru_maxrss * 1024


def lsp_session(cmd, work, ext, config, edits):
    """One session: the time to the first hover (start-up and the
    package's check), then cached requests and requests after edits of the
    main file and of a module it imports, as medians, and peak memory."""
    import statistics
    import time
    comment = "--" if ext == "luau" else "//"
    t0 = time.perf_counter_ns()
    c = LspClient(cmd, work, config)
    root = "file://" + work
    c.request("initialize", {"processId": os.getpid(), "rootUri": root, "workspaceFolders": [{"uri": root, "name": "w"}],
                             "capabilities": {"workspace": {"configuration": True}}})
    c.notify("initialized", {})
    docs = {}
    for name in ("main", "m0"):
        path = os.path.join(work, "%s.%s" % (name, ext))
        docs[name] = ("file://" + path, open(path).read())
        c.notify("textDocument/didOpen", {"textDocument": {"uri": docs[name][0], "languageId": "luau", "version": 1,
                                                          "text": docs[name][1]}})
    uri, text = docs["main"]
    lines = text.split("\n")
    line = next(i for i, l in enumerate(lines) if "M0.work0" in l)
    col = lines[line].index("work0")
    at = {"textDocument": {"uri": uri}, "position": {"line": line, "character": col + 1}}
    dot = {"textDocument": {"uri": uri}, "position": {"line": line, "character": col}}
    c.request("textDocument/hover", at)
    first = time.perf_counter_ns() - t0
    times = {"lsp_hover_ns": [], "lsp_completion_ns": [], "lsp_definition_ns": [], "lsp_edit_ns": [],
             "lsp_edit_import_ns": []}
    version = 1
    for i in range(edits):
        for metric, method, params in (("lsp_hover_ns", "textDocument/hover", at),
                                       ("lsp_completion_ns", "textDocument/completion", dot),
                                       ("lsp_definition_ns", "textDocument/definition", at)):
            t = time.perf_counter_ns()
            c.request(method, params)
            times[metric].append(time.perf_counter_ns() - t)
        for metric, name in (("lsp_edit_ns", "main"), ("lsp_edit_import_ns", "m0")):
            version += 1
            u, base = docs[name]
            t = time.perf_counter_ns()
            c.notify("textDocument/didChange", {"textDocument": {"uri": u, "version": version},
                                                "contentChanges": [{"text": base + "\n%s edit %d\n" % (comment, i)}]})
            c.request("textDocument/hover", at)
            times[metric].append(time.perf_counter_ns() - t)
    peak = c.close()
    out = {k: statistics.median(v) for k, v in times.items()}
    out["lsp_first_ns"] = first
    out["lsp_peak"] = peak
    return out


def lsp(runs):
    """: tork lsp against luau-lsp on the
    same package of about 10K lines (lspgen.py): the first hover after
    start-up, hover, completion and definition, a hover after an edit of
    the main file and of a module it imports, and peak memory."""
    srcdir = os.path.join(OUT, "lsp")
    run([sys.executable, os.path.join(HERE, "lspgen.py"), srcdir])
    run(["make", "-C", ROOT, "all"])
    servers = {"luau": ([fetch_luau_lsp(), "lsp", "--no-flags-enabled"], os.path.join(srcdir, "luau"), "luau",
                        {"platform": {"type": "standard"}, "sourcemap": {"enabled": False},
                         "fflags": {"sync": False, "enableByDefault": False}}),
               "tork": ([os.path.join(ROOT, "build", "make", "toolchain", "tork"), "lsp"], os.path.join(srcdir, "tork"),
                        "tork", {})}
    samples = {n: {} for n in servers}
    for i in range(runs):
        print("lsp run %d/%d" % (i + 1, runs), file=sys.stderr)
        for name in (["luau", "tork"] if i % 2 == 0 else ["tork", "luau"]):
            cmd, work, ext, config = servers[name]
            for k, v in lsp_session(cmd, work, ext, config, 10).items():
                samples[name].setdefault(k, []).append(v)
    return compare(samples, "lsp.json")


def check(runs):
    """: tork check against luau-analyze (in --!strict) on the
    same typed program of about 10K lines (checkgen.py): time and peak
    memory of the whole command."""
    srcdir = os.path.join(OUT, "check")
    run([sys.executable, os.path.join(HERE, "checkgen.py"), srcdir])
    run(["make", "-C", ROOT, "all"])
    analyze = os.path.join(os.path.dirname(build_luau()), "luau", "luau-analyze")
    cmds = {"luau": [analyze, os.path.join(srcdir, "check.luau")],
            "tork": [os.path.join(ROOT, "build", "make", "toolchain", "tork"), "check",
                     os.path.join(srcdir, "check.tork")]}
    samples = {n: {"check_ns": [], "check_peak": []} for n in cmds}
    for i in range(runs):
        print("check run %d/%d" % (i + 1, runs), file=sys.stderr)
        for name in (["luau", "tork"] if i % 2 == 0 else ["tork", "luau"]):
            t, peak = spawn_measure(cmds[name])
            samples[name]["check_ns"].append(t)
            samples[name]["check_peak"].append(peak)
    return compare(samples, "check.json")


def micro(runs):
    """Tork's values, allocator, strings and tables against Luau's and
    Lua's internals (micro.h). Runs alternate between the runtimes so
    machine drift affects both alike."""
    hosts = {"luau": os.path.join(os.path.dirname(build_luau()), "luau_micro"),
             "lua": os.path.join(os.path.dirname(build_lua()), "lua_micro"), "tork": build_tork()}
    samples = {n: {} for n in hosts}
    checks = set()
    for i in range(runs):
        print("micro run %d/%d" % (i + 1, runs), file=sys.stderr)
        for name, exe in rotated(hosts.items(), i):
            r = measure(exe, [])
            r.pop("peak_rss")
            checks.add(r.pop("check"))
            for k, v in r.items():
                samples[name].setdefault(k, []).append(v)
    if len(checks) != 1:
        sys.exit("micro: the runtimes did different work (checksums %s)" % sorted(checks))
    return compare(samples, "micro.json")


RUNTIMES = {
    # name: how to build its host, workload extension, compiler levels to try.
    # The reference is the faster level per workload.
    "luau": {"build": build_luau, "ext": ".luau", "levels": [1, 2], "size": luau_size},
    "luau-sandbox": {"build": build_luau, "ext": ".luau", "levels": [1, 2], "size": luau_size, "args": ["sandbox"]},
    "luau-native-sandbox": {"build": build_luau_native, "ext": ".luau", "levels": [2], "size": luau_native_size, "args": ["sandbox"]},
    "luau-native": {"build": build_luau_native, "ext": ".luau", "levels": [2], "size": luau_native_size},
    # One compiler level; the host ignores it.
    "lua": {"build": build_lua, "ext": ".lua", "levels": [0], "size": lua_size},
    "luajit": {"build": build_luajit, "ext": ".lua", "levels": [0], "size": luajit_size, "has_gc": False, "has_heap": False},
    "tork": {"build": build_tork_host, "ext": ".tork", "levels": [1, 2], "size": tork_size},
    "tork-sandbox": {"build": build_tork_host, "ext": ".tork", "levels": [1, 2], "size": tork_size, "args": ["sandbox"]},
    "tork-aot-sandbox": {"build": build_tork_aot, "compile": compile_tork_aot, "ext": ".tork", "levels": [2], "size": tork_aot_size, "args": ["sandbox"]},
    "tork-aot": {"build": build_tork_aot, "compile": compile_tork_aot, "ext": ".tork", "levels": [2], "size": tork_aot_size},
    "tork-aot-nochecks": {"build": build_tork_aot, "compile": compile_tork_aot_nochecks, "ext": ".tork", "levels": [2], "size": tork_aot_size},
    "tork-aot-ftlc": {"build": build_tork_aot_ftlc, "compile": compile_tork_aot_ftlc, "ext": ".tork", "levels": [2], "size": no_size, "available": lambda: resolve_ftlc() is not None},
    "swift": {"build": build_swift, "compile": compile_swift, "ext": ".swift", "levels": [0], "size": no_size, "has_gc": False, "has_heap": False, "available": lambda: resolve_swiftc() is not None},
    "python": {"build": build_python, "ext": ".py", "levels": [0], "size": no_size, "has_heap": False},
    "blood": {"build": build_blood, "compile": compile_blood, "ext": ".blood", "levels": [0], "size": no_size, "has_gc": False, "has_heap": False, "available": lambda: resolve_blood() is not None},
}


def base(runtime):
    """The runtime without its sandbox: it has the same build and files."""
    return runtime.removesuffix("-sandbox")


def find_workload(runtime, w):
    runtime = base(runtime)
    ext = RUNTIMES[runtime]["ext"]
    if runtime.startswith("tork"):
        dirs = [os.path.join(HERE, "tork", "workloads"), os.path.join(HERE, "tork", "aot_workloads")]
    elif runtime == "luau-native":
        # The annotated --!native version, where there is one.
        dirs = [os.path.join(HERE, "luau", "aot_workloads"), os.path.join(HERE, "luau", "workloads")]
    elif runtime == "luau":
        dirs = [os.path.join(HERE, "luau", "workloads"), os.path.join(HERE, "luau", "aot_workloads")]
    elif runtime == "lua":
        dirs = [os.path.join(HERE, "lua", "workloads"), os.path.join(HERE, "lua", "aot_workloads")]
    elif runtime == "luajit":
        dirs = [os.path.join(HERE, "luajit", "workloads"), os.path.join(HERE, "lua", "workloads"), os.path.join(HERE, "lua", "aot_workloads")]
    else:
        dirs = [WORKLOADS[runtime]]
    for d in dirs:
        p = os.path.join(d, w + ext)
        if os.path.exists(p):
            return p
    return None


# Limits of every process the harness starts, so that a runaway workload or
# compiler is stopped before it can freeze the machine.
MEMORY_LIMIT = 4 << 30
TIME_LIMIT = 120
BUILD_TIME_LIMIT = 900


def footprint(pid):
    """Bytes of memory a process uses now, 0 when unknown."""
    try:
        if platform.system() == "Darwin":
            info = (ctypes.c_uint64 * 12)()  # struct rusage_info_v0
            if ctypes.CDLL(None).proc_pid_rusage(pid, 0, ctypes.byref(info)) != 0:
                return 0
            return info[9]  # ri_phys_footprint
        with open("/proc/%d/statm" % pid) as f:
            return int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE")
    except (OSError, AttributeError, ValueError):
        return 0


def group_footprint(pgid):
    """The same for a compiler and the processes it started."""
    out = subprocess.run(["ps", "-axo", "pid=,pgid="], capture_output=True, text=True).stdout
    return sum(footprint(int(p)) for p, g in (line.split() for line in out.splitlines()) if int(g) == pgid)


class Guard:
    """Kills a process, or its group, that passes a limit; `why` says which."""

    def __init__(self, proc, limit, group=False):
        self.proc, self.limit, self.group, self.why = proc, limit, group, None
        self.done = threading.Event()
        self.thread = threading.Thread(target=self.watch, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, kind, *_):
        self.done.set()
        self.thread.join()
        if kind is not None:  # the harness itself is stopping
            self.kill()

    def kill(self):
        try:
            if self.group:
                os.killpg(self.proc.pid, signal.SIGKILL)
            else:
                os.kill(self.proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass

    def watch(self):
        end = time.monotonic() + self.limit
        while not self.done.wait(1.0 if self.group else 0.1):
            used = (group_footprint if self.group else footprint)(self.proc.pid)
            if used > MEMORY_LIMIT:
                self.why = "used more than %d MB" % (MEMORY_LIMIT >> 20)
            elif time.monotonic() > end:
                self.why = "ran for more than %d s" % self.limit
            if self.why:
                self.kill()
                return


def build_cmd(cmd, **kw):
    """subprocess.run(capture_output=True, text=True) for a compiler, with
    the limits above."""
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True, **kw)
    with Guard(proc, BUILD_TIME_LIMIT, group=True) as guard:
        out, err = proc.communicate()
    if guard.why:
        sys.exit("%s: stopped, it %s" % (" ".join(cmd), guard.why))
    return subprocess.CompletedProcess(cmd, proc.returncode, out, err)


def run(cmd):
    print("+ " + " ".join(cmd), file=sys.stderr)
    p = build_cmd(cmd)
    if p.returncode != 0:
        sys.exit("%s failed: %s" % (" ".join(cmd), (p.stderr or p.stdout).strip()))


def measure(host, args):
    """Runs a host and returns its JSON line, with the peak resident memory
    of the process as peak_rss."""
    cmd = (host if isinstance(host, list) else [host]) + args
    with tempfile.TemporaryFile("w+") as err:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=err, text=True)
        # The guard ends before wait4: until then the pid cannot be reused.
        with Guard(proc, TIME_LIMIT) as guard:
            out = proc.stdout.read()
        proc.stdout.close()
        peak = None
        if hasattr(os, "wait4"):
            _, status, ru = os.wait4(proc.pid, 0)
            proc.returncode = os.waitstatus_to_exitcode(status)
            peak = ru.ru_maxrss if platform.system() == "Darwin" else ru.ru_maxrss * 1024
        else:
            proc.wait()
        if guard.why:
            sys.exit("%s: stopped, it %s" % (" ".join(cmd), guard.why))
        if proc.returncode != 0:
            err.seek(0)
            sys.exit("%s failed: %s" % (" ".join(cmd), (err.read() or out).strip()))
    res = json.loads(out)
    res["peak_rss"] = peak
    return res


def summarize(samples):
    if any(s is None for s in samples):
        # A metric the runtime does not provide (Lua's GC step times).
        return {"median": None, "noise": 0.0, "n": 0}
    med = statistics.median(samples)
    mad = statistics.median([abs(s - med) for s in samples])
    return {"median": med, "noise": (mad / med) if med else 0.0, "n": len(samples)}


def check_results(w, results):
    """Stops when the versions of a workload did not return the same value.
    results: {(runtime, level): text}."""
    def value(text):
        try:
            return float(text)
        except ValueError:
            return text
    ref_key = next((k for k in results if base(k[0]) == SUBJECT), next(iter(results)))
    ref = value(results[ref_key])
    for (name, level), text in results.items():
        v = value(text)
        slack = CHECKSUM_EXCEPTIONS.get((w, name), 0)
        if v != ref and not (slack and isinstance(v, float) and abs(v - ref) <= slack):
            sys.exit("%s: checksum mismatch: %s -O%s returned %s, %s -O%s returned %s"
                     % (w, name, level, text, ref_key[0], ref_key[1], results[ref_key]))


def measure_workload(w, combos, runs, mem_runs=MEM_RUNS):
    """All metrics of one workload for every (runtime, host, path, level)
    combination. A "-sandbox" runtime shares the build of its base runtime and
    its compile figures, which the sandbox cannot change. Runs alternate between the combinations, so drift of the
    machine affects every runtime alike. Returns {(runtime, level): (metrics,
    result)}; checks that each combination's results agree."""
    prepared, built = [], {}
    for name, host, path, level in combos:
        comp_fn = RUNTIMES[name].get("compile")
        if comp_fn is not None and base(name) in built:
            prepared.append((name, built[base(name)], path, level, []))
        elif comp_fn is not None:
            arts = [comp_fn(host, w, path, level) for _ in range(min(runs, COMPILE_RUNS))]
            built[base(name)] = arts[-1]["exe"]
            prepared.append((name, arts[-1]["exe"], path, level, [a["compile"] for a in arts]))
        else:
            prepared.append((name, host, path, level, None))

    samples = {(c[0], c[3]): {} for c in prepared}
    results = {(c[0], c[3]): set() for c in prepared}
    for mode, names in list(MODES.items()):
        mode_runs = min(runs, mem_runs) if mode in ("mem", "gc") else runs
        if mode == "compile":
            # The compiled runtimes timed their builds above.
            for name, host, path, level, precomp in prepared:
                for c in precomp or []:
                    for n in names:
                        samples[(name, level)].setdefault(n, []).append(c[n])
            measured = {(c[0], c[3]) for c in prepared}
            shared = {k: (base(k[0]), k[1]) for k in measured if base(k[0]) != k[0] and (base(k[0]), k[1]) in measured}
            interp = [c for c in prepared if c[4] is None and (c[0], c[3]) not in shared]
            for i in range(mode_runs):
                for name, host, path, level, _ in rotated(interp, i):
                    r = measure(host, [mode, path, str(level)])
                    for n in names:
                        samples[(name, level)].setdefault(n, []).append(r[n])
            for key, source in shared.items():
                for n in names:
                    samples[key][n] = samples[source][n]
            continue
        # In "time" mode run -1 is a warm-up that is not counted: the first
        # start of a new executable includes the system's checks of the file.
        for i in range(-1 if mode == "time" else 0, mode_runs):
            for name, host, path, level, precomp in rotated(prepared, i):
                if mode == "gc" and not RUNTIMES[name].get("has_gc", True):
                    for n in names:
                        samples[(name, level)].setdefault(n, []).append(None)
                    continue
                args = ([mode] if precomp is not None else [mode, path, str(level)]) + RUNTIMES[name].get("args", [])
                r = measure(host, args)
                if "result" in r:
                    results[(name, level)].add(r["result"])
                if i < 0:
                    continue
                if not RUNTIMES[name].get("has_heap", True):
                    r["heap_peak"] = None
                for n in names:
                    samples[(name, level)].setdefault(n, []).append(r[n])
    out = {}
    for key, ms in samples.items():
        if len(results[key]) != 1:
            sys.exit("%s: results differ between runs: %s" % (key, sorted(results[key])))
        out[key] = ({n: summarize(v) for n, v in ms.items()}, next(iter(results[key])))
    check_results(w, {k: v[1] for k, v in out.items()})
    return out, prepared


# The pure-Luau JSON reference, fetched at a pinned
# release and checked; nothing of it is kept in the repository.
JSON_LUA = "https://raw.githubusercontent.com/rxi/json.lua/v0.1.2/json.lua"
JSON_LUA_SHA256 = "b13df59b32c77db3bec7a1619280ea77ee5014e715ccffaa4876d857e3e9ab87"


def json_workload(path):
    """build/bench/json/workload.<ext>: json.lua as `local json`, then the
    workload (Luau's or Lua's)."""
    import hashlib
    import urllib.request
    d = os.path.join(OUT, "json")
    lib = os.path.join(d, "json.lua")
    os.makedirs(d, exist_ok=True)
    if not os.path.exists(lib):
        print("+ fetch " + JSON_LUA, file=sys.stderr)
        with urllib.request.urlopen(JSON_LUA) as r, open(lib, "wb") as f:
            f.write(r.read())
    with open(lib, "rb") as f:
        src = f.read()
    if hashlib.sha256(src).hexdigest() != JSON_LUA_SHA256:
        sys.exit("json.lua does not match its pinned SHA-256; delete %s to fetch it again" % lib)
    # Not json.lua: that name is the library's.
    out = os.path.join(d, "workload" + os.path.splitext(path)[1])
    with open(path) as f:
        body = f.read()
    with open(out, "w") as f:
        f.write("local json = (function()\n" + src.decode() + "\nend)()\n" + body)
    return out


def measure_all(names, workloads, runs, mem_runs=MEM_RUNS, state=True):
    """Every runtime, alternating within each workload."""
    hosts = {n: RUNTIMES[n]["build"]() for n in names}
    data = {n: {"runtime": n, "workloads": {}, "state": {}, "size": RUNTIMES[n]["size"]()} for n in names}
    aot_state_exe = {}
    for w in workloads:
        combos = []
        for n in names:
            path = None if (w, n) in KNOWN_FAILURES else find_workload(n, w)
            if path:
                if w == "json" and base(n) in ("luau", "luau-native", "lua", "luajit"):
                    path = json_workload(path)
                combos += [(n, hosts[n], path, level) for level in RUNTIMES[n]["levels"]]
        if not combos:
            continue
        print("workload %s" % w, file=sys.stderr)
        res, prepared = measure_workload(w, combos, runs, mem_runs)
        for name, exe, _, _, precomp in prepared:
            if precomp is not None and name not in aot_state_exe:
                aot_state_exe[name] = exe
        for n in names:
            best = None
            for (rn, level), (metrics, result) in res.items():
                if rn != n:
                    continue
                if best is None or metrics["run_ns"]["median"] < best["metrics"]["run_ns"]["median"]:
                    best = {"level": level, "result": result, "metrics": metrics}
            if best:
                data[n]["workloads"][w] = best
    if not state:
        return data
    samples = {n: {m: [] for m in STATE_METRICS} for n in names}
    for i in range(runs):
        for n in rotated(names, i):
            if RUNTIMES[n].get("compile") is not None:
                if n.startswith("tork-aot") and n in aot_state_exe:
                    r = measure(aot_state_exe[n], ["state"])
                else:
                    r = {m: None for m in STATE_METRICS}
            else:
                r = measure(hosts[n], ["state"])
            for m in STATE_METRICS:
                samples[n][m].append(r[m])
    for n in names:
        data[n]["state"] = {m: summarize(samples[n][m]) for m in STATE_METRICS}
    return data


def verdict(metric, ref, other):
    """Tork-style comparison: lower is better for every metric."""
    band = max(ref["noise"], other["noise"])
    if band > noise_limit(metric):
        # Still clearly ahead when the two noise bands do not overlap
        #.
        if other["median"] * (1 + other["noise"]) < ref["median"] * (1 - ref["noise"]):
            return "ok"
        return "NOISY"
    if other["median"] <= ref["median"]:
        return "ok"
    if other["median"] <= ref["median"] * (1 + band):
        return "watch"
    return "WORSE"


# Never gated: peak_rss includes the host and the C library.
UNGATED_ALWAYS = {"peak_rss"}


def fmt(name, value):
    if value is None:
        return "-"
    if name.endswith("_ns"):
        return "%.3f ms" % (value / 1e6) if value >= 1e6 else "%.2f us" % (value / 1e3)
    if name.startswith(("heap", "alloc", "size", "compile_peak", "load_bytes", "state_bytes", "bytecode", "peak_rss")):
        return "%.1f KB" % (value / 1024)
    return str(value)


# Metrics reported but not gated, per workload. finalizers: a finalized
# instance lives one extra cycle, which explicit cleanup does not pay. map: on a heap that keeps growing Tork
# finishes more collections than Luau, which falls behind, and keeps a
# lower peak heap for it; records' peak heap is the same trade-off the
# other way. nbody: its run's one allocation past the
# stack is the first page of a size class, where Luau's larger state
# already has room.
UNGATED = {"finalizers": {"heap_peak", "alloc_total", "heap_live", "gc_pause_max_ns", "gc_total_ns"},
           "map": {"gc_total_ns"}, "nbody": {"alloc_total"}, "records": {"heap_peak"}}


def report(all_data, subject_name=SUBJECT):
    """One row per metric: subject's figure, then each other language's with
    subject's verdict against it. Returns True when a gated verdict fails."""
    subject = all_data[subject_name]
    others = [d for n, d in all_data.items() if n != subject_name]
    header = ["workload", "metric", subject_name, "noise"]
    for o in others:
        header += [o["runtime"], "noise", "verdict"]
    rows = []
    worse = False

    def add(label, metric, t, os_, gated=True):
        nonlocal worse
        row = [label, metric, fmt(metric, t["median"]), "%.2f%%" % (100 * t["noise"])]
        for o, r in os_:
            if r is None or r.get("median") is None or t.get("median") is None:
                row += ["-", "", ""]
                continue
            v = verdict(metric, r, t)
            if not gated or o in REPORT_ONLY or subject_name in REPORT_ONLY:
                v = "(%s)" % v
            else:
                worse = worse or v in ("WORSE", "NOISY")
            row += [fmt(metric, r["median"]), "%.2f%%" % (100 * r["noise"]), v]
        rows.append(row)

    for w, best in subject["workloads"].items():
        levels = ["%s -O%s" % (subject_name, best["level"])] + [
            "%s -O%s" % (o["runtime"], o["workloads"][w]["level"]) for o in others
            if w in o["workloads"] and o["runtime"] not in REPORT_ONLY]
        label = "%s (%s)" % (w, ", ".join(levels))
        for metric, t in best["metrics"].items():
            add(label, metric, t,
                [(o["runtime"], o["workloads"].get(w, {}).get("metrics", {}).get(metric)) for o in others],
                metric not in UNGATED.get(w, ()) and metric not in UNGATED_ALWAYS)
            label = ""
    label = "state"
    for metric, t in subject["state"].items():
        add(label, metric, t, [(o["runtime"], o["state"].get(metric)) for o in others])
        label = ""
    label = "size"
    for metric, v in subject["size"].items():
        if v is None:
            rows.append([label, metric, "-", ""] + ["-", "", ""] * len(others))
        else:
            add(label, metric, {"median": v, "noise": 0.0},
                [(o["runtime"], {"median": o["size"][metric], "noise": 0.0} if o["size"].get(metric) is not None else None)
                 for o in others])
        label = ""

    widths = [max(len(str(x)) for x in col) for col in zip(header, *rows)]
    line = "  ".join(h.ljust(wd) for h, wd in zip(header, widths))
    print(line)
    print("-" * len(line))
    for row in rows:
        print("  ".join(str(x).ljust(wd) for x, wd in zip(row, widths)))
    noisy = [r for r in rows if "NOISY" in r[4:]]
    if noisy:
        print("\nwarning: %d measurements have noise above their limit; rerun on an idle machine"
              % len(noisy))
    return worse


def cpu_model():
    try:
        if platform.system() == "Darwin":
            out = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"],
                                 capture_output=True, text=True).stdout.strip()
            if out:
                return out
        elif os.path.exists("/proc/cpuinfo"):
            for line in open("/proc/cpuinfo"):
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return "%s-%s" % (platform.system().lower(), platform.machine().lower())


def noisy_workloads(data):
    """The workloads with a run time above the noise limit."""
    bad = []
    for w in next(iter(data.values()))["workloads"]:
        for name, d in data.items():
            t = d["workloads"].get(w, {}).get("metrics", {}).get("run_ns")
            if t and t["noise"] > noise_limit("run_ns") and w not in bad:
                bad.append(w)
    return bad


def prepare_all():
    """Build all C/C++ measurement hosts and report available toolchains."""
    os.makedirs(OUT, exist_ok=True)
    ready = []
    for name in ("tork", "tork-aot", "luau", "luau-native", "lua", "luajit", "python"):
        RUNTIMES[name]["build"]()
        ready.append(name)
    for opt in ("tork-aot-ftlc", "swift", "blood"):
        if RUNTIMES[opt]["available"]():
            RUNTIMES[opt]["build"]()
            ready.append(opt)
        else:
            print("optional runtime not available (skipped): %s" % opt, file=sys.stderr)
    print("prepared runtimes: %s" % ", ".join(ready), file=sys.stderr)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("workloads", nargs="*", help="workload names (default: all)")
    ap.add_argument("--runs", type=int, default=15, help="runs per measurement (the gate requires at least 15)")
    ap.add_argument("--runtimes", help="comma-separated runtimes (default: those of the chosen suite)")
    ap.add_argument("--subject", help="subject runtime column in report (default: tork, or tork-aot with --aot)")
    ap.add_argument("--aot", action="store_true", help="run the 15-workload cross-language AOT benchmark suite")
    ap.add_argument("--aot-variants", action="store_true", help="compare Tork's own AOT builds: default, no loop checks, FTLC")
    ap.add_argument("--gate", action="store_true", help="exit with failure where Tork is worse than Luau, both sandboxed")
    ap.add_argument("--prepare", action="store_true", help="build all measurement hosts and verify toolchains")
    ap.add_argument("--blood-bin", help="path to blood compiler binary (default: $BLOOD_BIN, blood/toolchain/blood, or PATH)")
    ap.add_argument("--ftlc-bin", help="path to ftlc compiler binary (default: $FTLC_BIN, ftlc/toolchain/bin/ftlc, or PATH)")
    ap.add_argument("--rerun-noisy", action="store_true",
                    help="measure the workloads whose noise was above the limit once more and replace their results")
    ap.add_argument("--save", action="store_true", help="save the reference runtime's results as the baseline")
    ap.add_argument("--micro", action="store_true", help="run the data-structure micro-benchmarks instead")
    ap.add_argument("--front", action="store_true", help="run the lexer and parser benchmarks instead")
    ap.add_argument("--embed", action="store_true", help="run the C round-trip, hello-world and module benchmarks instead")
    ap.add_argument("--check", action="store_true", help="run the type checker benchmark against luau-analyze instead")
    ap.add_argument("--lsp", action="store_true", help="run the language server benchmark against luau-lsp instead")
    ap.add_argument("--tork-root", help="path to tork-lang/tork checkout (default: $TORK_ROOT or ../tork)")
    ap.add_argument("--out", help="the output folder (default: build/ in this repository)")
    args = ap.parse_args()
    global ROOT, OUT, BLOOD_BIN, FTLC_BIN
    if args.tork_root:
        ROOT = os.path.abspath(args.tork_root)
    if args.out:
        OUT = os.path.abspath(args.out)
    if args.blood_bin:
        BLOOD_BIN = os.path.abspath(args.blood_bin)
    if args.ftlc_bin:
        FTLC_BIN = os.path.abspath(args.ftlc_bin)
    if args.prepare:
        prepare_all()
        sys.exit(0)
    if args.check:
        os.makedirs(OUT, exist_ok=True)
        sys.exit(1 if check(args.runs) and args.gate else 0)
    if args.lsp:
        os.makedirs(OUT, exist_ok=True)
        sys.exit(1 if lsp(args.runs) and args.gate else 0)
    if args.front:
        sys.exit(1 if front(args.runs) and args.gate else 0)
    if args.embed:
        os.makedirs(OUT, exist_ok=True)
        sys.exit(1 if embed(args.runs) and args.gate else 0)
    if args.micro:
        os.makedirs(OUT, exist_ok=True)
        sys.exit(1 if micro(args.runs) and args.gate else 0)

    os.makedirs(OUT, exist_ok=True)
    if args.aot or args.aot_variants:
        subject_name = args.subject or "tork-aot"
        names = args.workloads or list(AOT_WORKLOADS)
        if args.runtimes:
            runtimes = [r.strip() for r in args.runtimes.split(",") if r.strip()]
        else:
            runtimes = []
            for r in (AOT_VARIANTS if args.aot_variants else AOT_RUNTIMES):
                avail = RUNTIMES[r].get("available")
                if avail is not None and not avail():
                    print("skipping unavailable runtime: %s" % r, file=sys.stderr)
                    continue
                runtimes.append(r)
        results_file = "aot-variants.json" if args.aot_variants else "results-aot.json"
    else:
        subject_name = args.subject or SUBJECT
        names = args.workloads or sorted(os.path.splitext(f)[0] for f in os.listdir(WORKLOADS["tork"]) if f.endswith(".tork"))
        runtimes = [r.strip() for r in args.runtimes.split(",") if r.strip()] if args.runtimes else list(VM_RUNTIMES)
        results_file = "results.json"

    for r in runtimes:
        if r not in RUNTIMES:
            sys.exit("unknown runtime %r (valid: %s)" % (r, ", ".join(RUNTIMES)))
    if subject_name not in runtimes:
        runtimes = [subject_name] + runtimes

    rerun = []
    if args.rerun_noisy:
        with open(os.path.join(OUT, results_file)) as f:
            old = json.load(f)
        all_data, runtimes = old["runtimes"], list(old["runtimes"])
        rerun = noisy_workloads(all_data)
        print("noisy: %s" % (", ".join(rerun) or "none"), file=sys.stderr)
        if rerun:
            # Whatever the new figures are, they replace the old ones.
            new = measure_all(runtimes, rerun, args.runs, state=False)
            for name in runtimes:
                all_data[name]["workloads"].update(new[name]["workloads"])
        rerun = sorted(set(rerun) | set(old["meta"].get("rerun", [])))
    else:
        all_data = measure_all(runtimes, names, args.runs, args.runs if args.gate else MEM_RUNS)
    for name in all_data:
        all_data[name]["runs"] = args.runs
        all_data[name]["machine"] = "%s-%s" % (platform.system().lower(), platform.machine().lower())

    write_results(results_file, all_data, runs=args.runs, rerun=rerun)
    if args.save:
        for name, (label, folder) in BASELINES.items():
            if name not in all_data:
                continue
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, "%s-%s.json" % (label, all_data[name]["machine"]))
            with open(path, "w") as f:
                json.dump(all_data[name], f, indent=1)
            print("saved %s" % path, file=sys.stderr)

    if args.gate:
        gated = {n: all_data[n] for n in GATE_RUNTIMES if n in all_data}
        if GATE_SUBJECT not in gated or len(gated) < 2:
            sys.exit("--gate needs the runtimes %s" % ", ".join(GATE_RUNTIMES))
        sys.exit(1 if report(gated, subject_name=GATE_SUBJECT) else 0)
    report(all_data, subject_name=subject_name)


if __name__ == "__main__":
    main()
