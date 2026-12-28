#!/usr/bin/env python3
"""Writes results.md and results-tools.md from the JSON
files in data/, so that no published number is copied by hand.

    python3 report.py             rewrite the reports from data/
    python3 report.py --publish   copy the last results from build/ to data/ first
    python3 report.py --verify    fail if a report does not match data/
"""

import argparse
import json
import math
import os
import re
import shutil
import sys

import bench

DATA = os.path.join(bench.HERE, "data")
TOOLS = ["micro", "front", "embed", "check", "lsp"]
FILES = ["results.json", "results-aot.json", "aot-variants.json", "crosscheck.json"] + [t + ".json" for t in TOOLS]
COLUMNS = {
    "tork": ("Tork", "interpreter, not sandboxed, as `tork run` runs scripts"),
    "tork-sandbox": ("Tork sandboxed", "interpreter, with frozen globals and an environment of its own (`tk_sandbox`)"),
    "luau": ("Luau", "interpreter, not sandboxed, otherwise like the next column"),
    "luau-sandbox": ("Luau sandboxed", "interpreter, as the `luau` command runs scripts: `luaL_sandbox`, its feature flags, in a coroutine"),
    "lua": ("Lua", "interpreter, as the `lua` command runs scripts, with its generational collector; Lua has no sandbox setting"),
    "tork-aot": ("Tork AOT", "compiled before running: `tork build --aot -O 2`, not sandboxed, as its executables are"),
    "tork-aot-sandbox": ("Tork AOT sandboxed", "the same executable code in a sandboxed state, as a host could load it"),
    "luau-native": ("Luau native", "compiled when the script loads: `--!native`, type annotations, `-O2`, not sandboxed"),
    "luau-native-sandbox": ("Luau native sandboxed", "the same, as `luau --codegen` runs scripts"),
    "luajit": ("LuaJIT", "compiled while running; stands for Lua, which has no compiler to native code"),
    "swift": ("Swift", "compiled before running: `swiftc -O -whole-module-optimization`"),
    "python": ("Python", "interpreter: `python3 -O`"),
    "blood": ("Blood", "compiled before running: `blood build --release --opt 3 --lto thin`"),
}
VARIANTS = {
    "tork-aot": ("Tork AOT", "the default"),
    "tork-aot-nochecks": ("No loop checks", "`--interrupts=off`: a host cannot stop a script inside a loop"),
    "tork-aot-ftlc": ("FTLC", "the generated C compiled by FTLC instead of `cc`"),
}


def load(name):
    with open(os.path.join(DATA, name)) as f:
        d = json.load(f)
    return d["meta"], d["runtimes"]


def table(header, rows, text=1):
    """The first `text` columns are left-aligned, the others are numbers."""
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * text + "---:|" * (len(header) - text)]
    return out + ["| " + " | ".join(r) + " |" for r in rows] + [""]


def ms(m):
    if not m or m["median"] is None:
        return "-"
    return "%.2f%s" % (m["median"] / 1e6, "*" if m["noise"] > 0.05 else "")


def kib(m):
    v = m["median"] if isinstance(m, dict) else m
    return "-" if v is None else "%.1f" % (v / 1024)


def mib(m):
    return "-" if not m or m["median"] is None else "%.1f" % (m["median"] / (1 << 20))


def geomean(values):
    return math.exp(sum(math.log(v) for v in values) / len(values)) if values else None


def cell(d, w, metric):
    return d["workloads"].get(w, {}).get("metrics", {}).get(metric)


def time_of(d, w):
    return cell(d, w, "run_ns")["median"]


def label(n):
    return (COLUMNS.get(n) or VARIANTS[n])[0]


def version(meta, n):
    """The version of column n's language, without the compiler's name and build."""
    language = {"nochecks": "tork"}.get(n.split("-")[-1], n.split("-")[0])
    return re.search(r"\d+(\.\d+)+", meta["versions"][language]).group()


def headed(meta, columns):
    """Column headings with the version under each name."""
    return ["%s<br>%s" % (label(n), version(meta, n)) for n in columns]


def average(data, subject, other, names):
    """How many times longer other takes than subject, on average."""
    return geomean([time_of(data[other], w) / time_of(data[subject], w) for w in names])


def versus(x):
    return "%.2fx as long" % x


def columns_table(meta, columns, texts):
    return table(["Column", "Version", "How it is built and run"], [[texts[n][0], version(meta, n), texts[n][1]] for n in columns], text=3)


def time_table(meta, data, columns, names):
    rows = [[w] + [ms(cell(data[n], w, "run_ns")) if cell(data[n], w, "run_ns") else "fails" for n in columns] for w in names]
    return table(["Workload"] + headed(meta, columns), rows)


def rerun_text(meta):
    return ", ".join("`%s`" % w for w in meta.get("rerun", [])) or "none"


def commits(meta, ameta):
    """The Tork commit of both parts, or of each."""
    a, b = ("commit `%s`%s" % (m["tork_commit"], " with uncommitted changes" if m["tork_modified"] else "") for m in (meta, ameta))
    return a if a == b else "without AOT: %s; with AOT: %s" % (a, b)


def main_report():
    meta, vm = load("results.json")
    ameta, aot = load("results-aot.json")
    assert meta["versions"] == ameta["versions"], "both parts must use the same versions"
    _, cross = load("crosscheck.json")
    v = meta["versions"]
    vnames = sorted(vm["tork"]["workloads"])
    anames = [w for w in bench.AOT_WORKLOADS if w in aot["tork-aot"]["workloads"]]
    vcols = [n for n in bench.VM_RUNTIMES if n in vm]
    acols = [n for n in bench.AOT_RUNTIMES if n in aot and n != "tork"]
    counts = {m: cell(vm["tork"], vnames[0], m)["n"] for m in ("run_ns", "heap_peak")}

    out = ["# Tork benchmarks", "",
           "Generated by `report.py` from `data/`; do not edit by hand.", "",
           "- **[Without AOT](#without-aot):** Tork, Luau and Lua, all interpreted, on %d workloads." % len(vnames),
           "- **[With AOT](#with-aot):** native Tork executables against Luau native, LuaJIT, Swift, Python and Blood, on %d workloads." % len(anames),
           "- **[Sandbox](#what-the-sandbox-changes):** both parts have a column with and one without it.",
           "- **[Are these numbers right?](#are-these-numbers-right)** compares them with the real commands.", ""]
    out += ["| Measured | |", "|---|---|",
            "| Date and machine | %s, %s, %s |" % (meta["date"], meta["cpu"], meta["os"]),
            "| Tork | %s, %s |" % (v["tork"], commits(meta, ameta)),
            "| Luau | %s |" % v["luau"],
            "| Lua | %s |" % v["lua"],
            "| LuaJIT | %s |" % v["luajit"],
            "| Swift | %s |" % v["swift"],
            "| Python | %s |" % v["python"],
            "| Blood | %s |" % v["blood"],
            "| C compiler for Tork AOT | %s |" % v["cc"],
            "| Runs | %d for each run time, %d for memory; tables show the median |" % (counts["run_ns"], counts["heap_peak"]),
            "| Load average | %.1f after the first part, %.1f after the second; the benchmark itself adds about 1 |" % (meta["load_average"][0], ameta["load_average"][0]),
            "| Measured again because of noise | without AOT: %s; with AOT: %s |" % (rerun_text(meta), rerun_text(ameta)), "",
            "Times are milliseconds, lower is better. `*` marks noise above 5%, too much for a conclusion.", ""]

    # Without AOT
    out += ["## Without AOT", "", "Every column is an interpreter. Tork and Luau use the faster of their compiler levels 1 and 2.", ""]
    out += columns_table(meta, vcols, COLUMNS)
    pairs = [("tork-sandbox", "luau-sandbox"), ("tork", "luau"), ("tork", "lua")]
    rows = []
    for a, b in pairs:
        faster = sum(time_of(vm[a], w) < time_of(vm[b], w) for w in vnames)
        rows.append(["%s against %s" % (label(a), label(b)), "%s takes %s" % (label(b), versus(average(vm, a, b, vnames))),
                     "%d of %d" % (faster, len(vnames))])
    out += table(["Same setup", "On average", "Tork is faster on"], rows, text=2)
    out += time_table(meta, vm, vcols, vnames)

    # With AOT
    out += ["## With AOT", "", "Each language in its fastest build. Only some of them compile before running:", ""]
    out += columns_table(ameta, acols, COLUMNS)
    rows = [[label(n), versus(average(aot, "tork-aot", n, anames)),
             "%d of %d" % (sum(time_of(aot["tork-aot"], w) < time_of(aot[n], w) for w in anames), len(anames))]
            for n in acols if n not in ("tork-aot", "tork-aot-sandbox")]
    rows.append(["Tork without AOT", versus(average(aot, "tork-aot", "tork", anames)),
                 "%d of %d" % (sum(time_of(aot["tork-aot"], w) < time_of(aot["tork"], w) for w in anames), len(anames))])
    out += table(["Against Tork AOT", "Takes, on average", "Tork AOT is faster on"], rows)
    out += time_table(ameta, aot, acols, anames)
    out += ["- `%s` fails in %s: %s." % (w, label(n), why) for (w, n), why in bench.KNOWN_FAILURES.items()]
    out += ["- `matmul`, `fannkuch`: Tork's arrays are untyped here and can hold any value; Swift's and Blood's are typed.",
            "- `classes`: Swift, Blood and Tork AOT remove most of the objects. Blood has no classes and uses values.",
            "- `strings`: Swift spends its time in `String(format:)`.", ""]

    # Sandbox
    out += ["## What the sandbox changes", "",
            "A sandboxed script cannot change the built-in functions, so an interpreter may call them directly.",
            "The table has every workload where the sandbox changes the time by more than 5%, and by more than the noise.", ""]
    rows, quiet = [], []
    for data, names, plain in ((vm, vnames, "tork"), (vm, vnames, "luau"), (aot, anames, "tork-aot"), (aot, anames, "luau-native")):
        found = []
        for w in names:
            a, b = cell(data[plain], w, "run_ns"), cell(data[plain + "-sandbox"], w, "run_ns")
            if b is None:
                continue
            change = b["median"] / a["median"] - 1
            if abs(change) > max(0.05, a["noise"] + b["noise"]):
                found.append((change, [label(plain), w, ms(a), ms(b), "%+.0f%%" % (100 * change)]))
        rows += [r for _, r in sorted(found, key=lambda x: x[0])]
        if not found:
            quiet.append(label(plain))
    out += table(["", "Workload", "Not sandboxed", "Sandboxed", "Time"], rows, text=2)
    if quiet:
        out += ["No workload changes by more than 5%% for: %s." % ", ".join(quiet), ""]
    if any(r[0] == "Tork AOT" and r[1] == "strings" for r in rows):
        out += ["Tork AOT is slower on `strings` because its compiled code recognises `String(format:)` only in the",
                "state's own globals, not in a sandboxed script's environment.", ""]

    # Checks
    out += ["## Are these numbers right?", "",
            "**Same result.** Every language returns the same value for each workload, or the run stops. Three",
            "differences are allowed, all in Lua and explained in `bench.py`: `vectors`, `sort` and `records`.", "",
            "**Same time as the real commands.** `crosscheck.py` runs the same workloads through the commands",
            "people use, taking turns with the benchmark's own programs. A pair agrees within 10%, or within 2 ms",
            "where only the whole process can be timed.", ""]
    commands = {"tork": "`tork run`", "luau-sandbox": "`luau -O2`", "lua": "`lua`", "tork-aot": "`tork build --aot`",
                "luau-native-sandbox": "`luau --codegen -O2`", "luajit": "`luajit`"}
    rows = []
    for n, command in commands.items():
        mine = [r for r in cross if r["column"] == n]
        # A whole-process time of a few ms is mostly the start of the process.
        long = [r for r in mine if not r["whole_process"] or r["command_ms"] > 10]
        rows.append([label(n), command, "%d of %d" % (sum(r["agree"] for r in mine), len(mine)),
                     "%+.1f%%" % (100 * (geomean([r["harness_ms"] / r["command_ms"] for r in long]) - 1))])
    out += table(["Column", "Command", "Agree", "Benchmark against command, on average"], rows, text=2)
    off = [r for r in cross if not r["agree"]]
    if off:
        out += ["These do not agree:", ""]
        out += table(["Column", "Workload", "Benchmark", "Command"],
                     [[label(r["column"]), r["workload"], "%.2f" % r["harness_ms"], "%.2f" % r["command_ms"]] for r in off], text=2)
    both = [w for w in anames if w in vnames]
    diffs = {w: time_of(aot["tork"], w) / time_of(vm["tork"], w) - 1 for w in both}
    worst = max(both, key=lambda w: abs(diffs[w]))
    out += ["**Same setup.** `check_sandbox.py` confirms that every Tork and Luau column runs with or without the",
            "sandbox, as its name says.", ""]
    out += ["**Same time when measured again.** The Tork interpreter runs %d workloads in both parts, at different" % len(both),
            "times. The two results differ by %.1f%% on average and by at most %.1f%% (`%s`)." % (
                100 * sum(abs(d) for d in diffs.values()) / len(both), 100 * abs(diffs[worst]), worst), "",
            "Differences of a few percent between two columns are therefore not certain.", ""]

    # Memory, compile time, size
    out += ["## Memory", "", "Peak resident memory of the whole process, MiB. It includes the program itself and, for scripts, the compiler.", "",
            "### Without AOT", ""]
    out += table(["Workload"] + headed(meta, vcols), [[w] + [mib(cell(vm[n], w, "peak_rss")) for n in vcols] for w in vnames])
    out += ["### With AOT", ""]
    out += table(["Workload"] + headed(ameta, acols), [[w] + [mib(cell(aot[n], w, "peak_rss")) for n in acols] for w in anames])
    out += ["## Compile time with AOT", "",
            "Milliseconds. Tork, Swift and Blood: the whole build of one program with nothing cached, linking included.",
            "Luau native: compiling and loading the script. LuaJIT and Python: compiling to bytecode only.", ""]
    ccols = [n for n in acols if not n.endswith("-sandbox")]

    def built(n, w):
        c, l = cell(aot[n], w, "compile_ns"), cell(aot[n], w, "load_ns")
        t = c["median"] + (l["median"] if n == "luau-native" else 0)
        return ("%.0f" if t >= 1e7 else "%.2f") % (t / 1e6) + ("*" if c["noise"] > 0.05 else "")
    out += table(["Workload"] + headed(ameta, ccols), [[w] + [built(n, w) for n in ccols] for w in anames])
    three = [vm[n] for n in ("tork", "luau", "lua")]
    out += ["## Size without AOT", "", "KiB. Bytecode is the sum of the %d workloads. State is a new state with the standard libraries." % len(vnames), ""]
    out += table([""] + headed(meta, ["tork", "luau", "lua"]), [
        ["Runtime code"] + [kib(d["size"]["size_runtime"]) for d in three],
        ["Runtime and compiler code"] + [kib(d["size"]["size_runtime_compiler"]) for d in three],
        ["State memory"] + [kib(d["state"]["state_bytes"]) for d in three],
        ["Bytecode"] + ["%.1f" % (sum(cell(d, w, "bytecode_size")["median"] for w in vnames) / 1024) for d in three]])
    out += ["## Differences between the versions", "",
            "The versions do the same work with the usual code of each language. These differences remain:", "",
            "- `json`: Tork's Foundation parses JSON in C; Luau and Lua run rxi/json.lua, a script.",
            "- `named`: Tork checks argument labels; Luau and Lua pass a table of options.",
            "- `vectors`, `geometry`, `buffers`: Lua has no vector or buffer type and uses tables.",
            "- `sort`: Lua's exact 64-bit integers give another pseudo-random sequence of the same length.", ""]
    return "\n".join(out)


TOOL_TEXT = {
    "micro": ("Allocator, strings and tables", "Each runtime's internal functions, without its C API. Times are ns per operation; `_bytes` are bytes per element or string."),
    "front": ("Lexer and parser", "On the same generated program of about 1.5 MB. Lua's parser also generates code."),
    "embed": ("Embedding and start-up", "A call from C into a script that calls C, a userdata field read, starting the command on a hello-world file and on 30 modules, and file I/O."),
    "check": ("Type checker", "`tork check` against `luau-analyze` on the same typed program of about 10,000 lines."),
    "lsp": ("Language server", "`tork lsp` against luau-lsp %s on the same package of about 10,000 lines." % bench.LUAU_LSP_VERSION),
}


def amount(metric, v):
    if metric.endswith("_peak"):
        return "%.2f MiB" % (v / (1 << 20))
    if metric.endswith("_ns") and v >= 1e6:
        return "%.2f ms" % (v / 1e6)
    if metric.endswith("_ns") and v >= 1e4:
        return "%.1f us" % (v / 1e3)
    return "%.2f%s" % (v, " ns" if metric.endswith(("_ns", "_per_byte")) else " ms" if metric.endswith("_ms") else " B")


def variants():
    meta, data = load("aot-variants.json")
    names = [w for w in bench.AOT_WORKLOADS if w in data["tork-aot"]["workloads"]]
    columns = [n for n in VARIANTS if n in data]
    out = ["## Tork's own AOT builds", "", "Milliseconds, %d runs. `cc` is %s; FTLC is %s." % (meta["runs"], meta["versions"]["cc"], meta["versions"]["ftlc"]), ""]
    out += columns_table(meta, columns, VARIANTS)
    out += time_table(meta, data, columns, names)
    out += ["On average: " + ", ".join("%s takes %s" % (label(n), versus(average(data, "tork-aot", n, names))) for n in columns[1:]) + ".", ""]
    return out


def tools():
    meta, data = load("micro.json")
    n = next(iter(data["tork"].values()))["n"]
    out = ["# Tork, Luau and Lua: runtime internals and tools", ""]
    out += ["Generated by `report.py` from `data/`; do not edit by hand. The main report is [results.md](results.md).", "",
            "Measured %s on %s: Tork %s (commit `%s`), Luau %s and Lua %s, %d runs, medians." % (
                meta["date"], meta["cpu"], meta["versions"]["tork"], meta["tork_commit"], meta["versions"]["luau"], meta["versions"]["lua"], n), ""]
    out += ["`Verdict` compares Tork with Luau: `ok` is equal or better, `watch` is within the noise, and `NOISY`",
            "means too much noise to judge. Lua is shown for reference.", ""]
    for name in TOOLS:
        tmeta, data = load(name + ".json")
        order = [r for r in ("tork", "luau", "lua") if r in data]
        out += ["## " + TOOL_TEXT[name][0], "", TOOL_TEXT[name][1], ""]
        heads = ["luau-lsp<br>" + bench.LUAU_LSP_VERSION if (name, r) == ("lsp", "luau") else headed(tmeta, [r])[0] for r in order]
        rows = []
        for metric, t in data["tork"].items():
            row = ["`%s`" % metric]
            for r in order:
                m = data[r][metric]
                row.append(amount(metric, m["median"]) + ("*" if m["noise"] > 0.05 else ""))
            rows.append(row + [bench.verdict(metric, data["luau"][metric], t)])
        out += table(["Metric"] + heads + ["Verdict"], rows)
    return "\n".join(out + variants())


REPORTS = {"results.md": main_report, "results-tools.md": tools}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--publish", action="store_true", help="copy the last results from build/ to data/ first")
    ap.add_argument("--verify", action="store_true", help="fail if a report does not match data/")
    args = ap.parse_args()
    if args.publish:
        os.makedirs(DATA, exist_ok=True)
        for f in FILES:
            shutil.copyfile(os.path.join(bench.OUT, f), os.path.join(DATA, f))
    bad = []
    for name, fn in REPORTS.items():
        path = os.path.join(bench.HERE, name)
        text = fn()
        if args.verify:
            if not os.path.exists(path) or open(path).read() != text:
                bad.append(name)
        else:
            with open(path, "w") as f:
                f.write(text)
            print("wrote " + name)
    if bad:
        sys.exit("does not match data/: " + ", ".join(bad))


if __name__ == "__main__":
    main()
