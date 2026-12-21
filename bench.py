#!/usr/bin/env python3
"""Benchmark harness: measures every gated metric for each runtime.

    python3 bench.py                 measure and print the report: Tork against Luau and Lua
    python3 bench.py --save          also save the other languages' baselines
    python3 bench.py --runs 5 fib    quick run of one workload
    python3 bench.py --micro         data-structure micro-benchmarks
    python3 bench.py --front         lexer and parser benchmarks
    python3 bench.py --check         tork check against luau-analyze
    python3 bench.py --lsp           tork lsp against luau-lsp

Each runtime is a measurement host that speaks the protocol documented in
luau/host.cpp. Each language has its folder: its host, and its workloads as
<lang>/workloads/<name>.<ext>. Adding a language means adding its folder
and a RUNTIMES entry; the report does not change. All generated files go under build/.
"""

import argparse
import json
import os
import platform
import statistics
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# The suite finds Tork through TORK_ROOT (or --tork-root; sibling ../tork by default).
ROOT = os.path.abspath(os.environ.get("TORK_ROOT") or os.path.join(HERE, "..", "tork"))
OUT = os.path.join(HERE, "build")
# One folder per language: <lang>/workloads/<name>.<ext>.
WORKLOADS = {n: os.path.join(HERE, n, "workloads") for n in ("luau", "lua", "tork")}
# Tork is measured against each other language; the languages in
# REPORT_ONLY get verdicts in parentheses that never fail a run.
SUBJECT = "tork"
REPORT_ONLY = {"lua"}
BASELINES = {"luau": ("luau-0.741", os.path.join(HERE, "luau", "baseline")),
             "lua": ("lua-5.5.1", os.path.join(HERE, "lua", "baseline"))}

# : a measurement whose run-to-run noise is above its limit is
# invalid. The comparison band is the measured noise, not the limit.
NOISE_LIMIT = 0.05
NOISE_LIMITS = {"gc_pause_max_ns": 0.15, "gc_total_ns": 0.15}


def noise_limit(metric):
    return NOISE_LIMITS.get(metric, NOISE_LIMIT)

MODES = {
    "time": ["run_ns"],
    "mem": ["heap_peak", "alloc_total", "heap_live"],
    "gc": ["gc_pause_max_ns", "gc_total_ns"],
    "compile": ["compile_ns", "compile_peak", "bytecode_size", "load_ns", "load_bytes"],
}
STATE_METRICS = ["state_ns", "state_bytes"]



def build_luau():
    build = os.path.join(OUT, "luau")
    src = os.path.join(HERE, "luau")
    if not os.path.exists(os.path.join(build, "CMakeCache.txt")):
        run(["cmake", "-S", src, "-B", build, "-DCMAKE_BUILD_TYPE=Release"])
    run(["cmake", "--build", build, "--config", "Release", "-j", str(os.cpu_count() or 4)])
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
    run(["cmake", "--build", build, "--config", "Release", "-j", str(os.cpu_count() or 4)])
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


def build_tork():
    """Builds Tork's measurement hosts; returns the micro-benchmark host."""
    require_tork_root()
    build = os.path.join(OUT, "tork")
    src = os.path.join(HERE, "tork")
    if not os.path.exists(os.path.join(build, "CMakeCache.txt")):
        run(["cmake", "-S", src, "-B", build, "-DCMAKE_BUILD_TYPE=Release", "-DTORK_ROOT=" + ROOT])
    run(["cmake", "--build", build, "--config", "Release", "-j", str(os.cpu_count() or 4)])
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
        for name, (exe, src) in hosts.items():
            r = measure(exe, [src, "5"])
            for k in ("bytes", "tokens"):
                r.pop(k)
            for k, v in r.items():
                samples[name].setdefault(k, []).append(v)
    return compare(samples, "front.json")


def compare(samples, out, ref_name="luau", other=SUBJECT):
    """Writes the summaries to build/bench/<out> and prints other's metrics
    against ref_name's and those of any further runtime in samples (each
    with its verdict); returns True when a gated metric is worse or too
    noisy. Runtimes in REPORT_ONLY get verdicts in parentheses."""
    data = {n: {k: summarize(v) for k, v in m.items()} for n, m in samples.items()}
    with open(os.path.join(OUT, out), "w") as f:
        json.dump(data, f, indent=1)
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
        for name, (host, cli, mods) in hosts.items():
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
        order = ["luau", "lua", "tork"]
        for name in (order if i % 2 == 0 else order[::-1]):
            samples[name]["fileio_ns"].append(measure(fileio[name][0], fileio[name][1:])["fileio_ns"])
    return compare(samples, "embed.json")


def spawn_measure(cmd):
    """Runs cmd and returns its wall time in nanoseconds and its peak
    resident memory in bytes (macOS reports bytes, Linux kilobytes)."""
    import time
    t0 = time.perf_counter_ns()
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _, status, ru = os.wait4(proc.pid, 0)
    t = time.perf_counter_ns() - t0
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
                sys.exit("the language server exited")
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
        for name, exe in hosts.items():
            r = measure(exe, [])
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
    # One compiler level; the host ignores it.
    "lua": {"build": build_lua, "ext": ".lua", "levels": [0], "size": lua_size},
    "tork": {"build": build_tork_host, "ext": ".tork", "levels": [1, 2], "size": tork_size},
}


def run(cmd):
    print("+ " + " ".join(cmd), file=sys.stderr)
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)


def measure(host, args):
    out = subprocess.run([host] + args, capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit("%s %s failed: %s" % (host, " ".join(args), out.stderr.strip()))
    return json.loads(out.stdout)


def summarize(samples):
    if any(s is None for s in samples):
        # A metric the runtime does not provide (Lua's GC step times).
        return {"median": None, "noise": 0.0}
    med = statistics.median(samples)
    mad = statistics.median([abs(s - med) for s in samples])
    return {"median": med, "noise": (mad / med) if med else 0.0}


def measure_workload(combos, runs):
    """All metrics of one workload for every (runtime, host, path, level)
    combination. Runs alternate between the combinations, so drift of the
    machine affects every runtime alike. Returns {(runtime, level): (metrics,
    result)}; checks that each combination's results agree."""
    samples = {(c[0], c[3]): {} for c in combos}
    results = {(c[0], c[3]): set() for c in combos}
    for mode, names in list(MODES.items()):
        for _ in range(runs):
            for name, host, path, level in combos:
                r = measure(host, [mode, path, str(level)])
                if "result" in r:
                    results[(name, level)].add(r["result"])
                for n in names:
                    samples[(name, level)].setdefault(n, []).append(r[n])
    out = {}
    for key, ms in samples.items():
        if len(results[key]) != 1:
            sys.exit("%s: results differ between runs: %s" % (key, sorted(results[key])))
        out[key] = ({n: summarize(v) for n, v in ms.items()}, next(iter(results[key])))
    return out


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


def measure_all(names, workloads, runs):
    """Every runtime, alternating within each workload."""
    hosts = {n: RUNTIMES[n]["build"]() for n in names}
    data = {n: {"runtime": n, "workloads": {}, "state": {}, "size": RUNTIMES[n]["size"]()} for n in names}
    for w in workloads:
        combos = []
        for n in names:
            path = os.path.join(WORKLOADS[n], w + RUNTIMES[n]["ext"])
            if os.path.exists(path):
                if w == "json" and n in ("luau", "lua"):
                    path = json_workload(path)
                combos += [(n, hosts[n], path, level) for level in RUNTIMES[n]["levels"]]
        print("workload %s" % w, file=sys.stderr)
        res = measure_workload(combos, runs)
        for n in names:
            best = None
            for (rn, level), (metrics, result) in res.items():
                if rn != n:
                    continue
                if best is None or metrics["run_ns"]["median"] < best["metrics"]["run_ns"]["median"]:
                    best = {"level": level, "result": result, "metrics": metrics}
            if best:
                data[n]["workloads"][w] = best
    samples = {n: {m: [] for m in STATE_METRICS} for n in names}
    for _ in range(runs):
        for n in names:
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


def fmt(name, value):
    if value is None:
        return "-"
    if name.endswith("_ns"):
        return "%.3f ms" % (value / 1e6) if value >= 1e6 else "%.2f us" % (value / 1e3)
    if name.startswith(("heap", "alloc", "size", "compile_peak", "load_bytes", "state_bytes", "bytecode")):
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


def report(all_data):
    """One row per metric: Tork's figure, then each other language's with
    Tork's verdict against it. Returns True when a gated verdict fails."""
    subject = all_data[SUBJECT]
    others = [d for n, d in all_data.items() if n != SUBJECT]
    header = ["workload", "metric", SUBJECT, "noise"]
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
            if not gated or o in REPORT_ONLY:
                v = "(%s)" % v
            else:
                worse = worse or v in ("WORSE", "NOISY")
            row += [fmt(metric, r["median"]), "%.2f%%" % (100 * r["noise"]), v]
        rows.append(row)

    for w, best in subject["workloads"].items():
        levels = ["%s -O%s" % (SUBJECT, best["level"])] + [
            "%s -O%s" % (o["runtime"], o["workloads"][w]["level"]) for o in others
            if w in o["workloads"] and o["runtime"] not in REPORT_ONLY]
        label = "%s (%s)" % (w, ", ".join(levels))
        for metric, t in best["metrics"].items():
            add(label, metric, t,
                [(o["runtime"], o["workloads"].get(w, {}).get("metrics", {}).get(metric)) for o in others],
                metric not in UNGATED.get(w, ()))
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


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("workloads", nargs="*", help="workload names (default: all)")
    ap.add_argument("--runs", type=int, default=15, help="runs per measurement (the gate requires at least 15)")
    ap.add_argument("--runtimes", help="comma-separated runtimes (default: all)")
    ap.add_argument("--save", action="store_true", help="save the reference runtime's results as the baseline")
    ap.add_argument("--micro", action="store_true", help="run the data-structure micro-benchmarks instead")
    ap.add_argument("--front", action="store_true", help="run the lexer and parser benchmarks instead")
    ap.add_argument("--embed", action="store_true", help="run the C round-trip, hello-world and module benchmarks instead")
    ap.add_argument("--check", action="store_true", help="run the type checker benchmark against luau-analyze instead")
    ap.add_argument("--lsp", action="store_true", help="run the language server benchmark against luau-lsp instead")
    ap.add_argument("--tork-root", help="path to tork-lang/tork checkout (default: $TORK_ROOT or ../tork)")
    ap.add_argument("--out", help="the output folder (default: build/ in this repository)")
    args = ap.parse_args()
    global ROOT, OUT
    if args.tork_root:
        ROOT = os.path.abspath(args.tork_root)
    if args.out:
        OUT = os.path.abspath(args.out)
    if args.check:
        os.makedirs(OUT, exist_ok=True)
        sys.exit(1 if check(args.runs) else 0)
    if args.lsp:
        os.makedirs(OUT, exist_ok=True)
        sys.exit(1 if lsp(args.runs) else 0)
    if args.front:
        sys.exit(1 if front(args.runs) else 0)
    if args.embed:
        os.makedirs(OUT, exist_ok=True)
        sys.exit(1 if embed(args.runs) else 0)
    if args.micro:
        os.makedirs(OUT, exist_ok=True)
        sys.exit(1 if micro(args.runs) else 0)

    names = args.workloads or sorted(os.path.splitext(f)[0] for f in os.listdir(WORKLOADS[SUBJECT]) if f.endswith(".tork"))
    os.makedirs(OUT, exist_ok=True)
    all_data = {}
    runtimes = args.runtimes.split(",") if args.runtimes else list(RUNTIMES)
    all_data = measure_all(runtimes, names, args.runs)
    for name in all_data:
        all_data[name]["runs"] = args.runs
        all_data[name]["machine"] = "%s-%s" % (platform.system().lower(), platform.machine().lower())

    with open(os.path.join(OUT, "results.json"), "w") as f:
        json.dump(all_data, f, indent=1)
    if args.save:
        for name, (label, folder) in BASELINES.items():
            if name not in all_data:
                continue
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, "%s-%s.json" % (label, all_data[name]["machine"]))
            with open(path, "w") as f:
                json.dump(all_data[name], f, indent=1)
            print("saved %s" % path, file=sys.stderr)

    worse = report(all_data)
    sys.exit(1 if worse and len(all_data) > 1 else 0)


if __name__ == "__main__":
    main()
