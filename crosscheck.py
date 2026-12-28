#!/usr/bin/env python3
"""Checks the harness against the real commands: tork run, luau, lua, luajit
and executables from tork build --aot.

    python3 crosscheck.py [--runs 5] [workload ...]

Each workload runs unchanged in both, except that the copy for the command
prints its own time: a clock is read at the top, and again after the value
the workload returns. Runs alternate between the harness and the command.
Results go to build/crosscheck.json. A difference above 10% is listed.

AOT executables are timed as whole processes, less the time of an empty
program: a clock read inside the script changes the code the compiler makes.
"""

import argparse
import os
import statistics
import sys
import time

import bench

# A larger difference is listed. Whole-process times also vary by about 2 ms
# with the start of the process, which decides for very short workloads.
LIMIT, PROCESS_LIMIT_MS = 0.10, 2.0
# These return a function that the host calls once every task has finished, so
# the script cannot time itself; the whole process is timed instead, less the
# time of an empty script.
WHOLE_PROCESS = {("tork", "channels"), ("tork", "tasks")}
CLOCKS = {".tork": ("let clock0 = OS.clock()", "let value0 = %s", 'print("ms", (OS.clock() - clock0) * 1000, value0)'),
          ".lua": ("local clock0 = os.clock()", "local value0 = %s", 'print("ms", (os.clock() - clock0) * 1000, value0)')}
CLOCKS[".luau"] = CLOCKS[".lua"]


def timed_copy(path, folder):
    """The workload at path, printing the milliseconds it took."""
    ext = os.path.splitext(path)[1]
    start, keep, show = CLOCKS[ext]
    lines = open(path).read().rstrip().split("\n")
    assert lines[-1].startswith("return "), path
    # The clock starts after the imports, --!native and first comments.
    at = 0
    while lines[at].startswith(("--", "//", "import ")) or not lines[at].strip():
        at += 1
    lines.insert(at, start)
    lines[-1:] = [keep % lines[-1][len("return "):], show]
    os.makedirs(folder, exist_ok=True)
    out = os.path.join(folder, os.path.basename(path))
    with open(out, "w") as f:
        f.write("\n".join(lines) + "\n")
    return out


def run_command(cmd, **kw):
    """(seconds of the whole process, output), under the harness's limits."""
    t0 = time.perf_counter()
    p = bench.build_cmd(cmd, **kw)
    t = time.perf_counter() - t0
    if p.returncode != 0:
        sys.exit("%s failed: %s" % (" ".join(cmd), (p.stderr or p.stdout).strip()))
    return t, p.stdout


def luajit_command():
    """LuaJIT's own command, linked with the library the harness uses."""
    host = bench.build_luajit()
    src = os.path.join(bench.HERE, "luajit", "src", "src")
    exe = os.path.join(os.path.dirname(host), "luajit")
    if not os.path.exists(exe):
        bench.run(["cc", "-O2", "-I" + src, os.path.join(src, "luajit.c"), os.path.join(src, "libluajit.a"), "-lm", "-o", exe])
    return exe


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("workloads", nargs="*")
    ap.add_argument("--runs", type=int, default=5)
    args = ap.parse_args()
    folder = os.path.join(bench.OUT, "crosscheck")
    os.makedirs(folder, exist_ok=True)
    hosts = {n: bench.RUNTIMES[n]["build"]() for n in
             ("tork", "luau-sandbox", "lua", "tork-aot", "luau-native-sandbox", "luajit")}
    tork = hosts["tork-aot"][0]
    luau = os.path.join(os.path.dirname(hosts["luau-sandbox"]), "luau", "luau")
    lua = os.path.join(os.path.dirname(hosts["lua"]), "lua")
    commands = {  # column: the command that runs a script the same way
        "tork": lambda f: [tork, "run", f],
        "luau-sandbox": lambda f: [luau, "-O2", f],
        "lua": lambda f: [lua, f],
        "tork-aot": None,
        "luau-native-sandbox": lambda f: [luau, "--codegen", "-O2", f],
        "luajit": lambda f, exe=luajit_command(): [exe, f],
    }
    vm = sorted(f[:-5] for f in os.listdir(bench.WORKLOADS["tork"]) if f.endswith(".tork"))
    empty = os.path.join(folder, "empty.tork")
    open(empty, "w").close()
    rows = []
    for column, command in commands.items():
        native = column in bench.AOT_RUNTIMES and column != "tork"
        for w in bench.AOT_WORKLOADS if native else vm:
            if args.workloads and w not in args.workloads:
                continue
            path = bench.find_workload(column, w)
            if w == "json" and column != "tork":
                path = bench.json_workload(path)
            # tork run compiles at -O1.
            level = {"lua": 0, "luajit": 0, "tork": 1}.get(column, 2)
            whole = column == "tork-aot" or (column, w) in WHOLE_PROCESS
            script = path if whole else timed_copy(path, os.path.join(folder, column))
            if column == "tork-aot":
                harness = [bench.compile_tork_aot(hosts[column], w, path, 2)["exe"], ["time"]]
                exe = os.path.join(folder, column, w)
                os.makedirs(os.path.dirname(exe), exist_ok=True)
                run_command([tork, "build", "--aot", "-O", "2", script, "-o", exe], cwd=folder)  # its cache goes to the current folder
                run_command([tork, "build", "--aot", "-O", "2", empty, "-o", exe + "-empty"], cwd=folder)
                cmd, nothing = [exe], [exe + "-empty"]
                run_command(cmd), run_command(nothing)  # the first start is slower
            else:
                harness = [hosts[column], ["time", path, str(level)] + bench.RUNTIMES[column].get("args", [])]
                cmd, nothing = command(script), command(empty)
            bench.measure(*harness)  # a first start, not counted
            ours, theirs = [], []
            for _ in range(args.runs):
                ours.append(bench.measure(*harness)["run_ns"] / 1e6)
                if whole:
                    theirs.append(1000 * (run_command(cmd)[0] - run_command(nothing)[0]))
                else:
                    line = [x for x in run_command(cmd)[1].splitlines() if x.startswith("ms")][-1]
                    theirs.append(float(line.split()[1]))
            a, b = statistics.median(ours), statistics.median(theirs)
            agree = abs(a / b - 1) <= LIMIT or (whole and abs(a - b) <= PROCESS_LIMIT_MS)
            rows.append({"column": column, "workload": w, "harness_ms": a, "command_ms": b, "whole_process": whole, "agree": agree})
            print("%-20s %-13s %9.2f %9.2f  %+6.1f%%%s" % (column, w, a, b, 100 * (a / b - 1),
                                                           "" if agree else "  <<<"), flush=True)
    bench.write_results("crosscheck.json", rows, runs=args.runs)


if __name__ == "__main__":
    main()
