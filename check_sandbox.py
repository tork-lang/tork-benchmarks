#!/usr/bin/env python3
"""Checks that each column of the reports really runs with or without the sandbox.

    python3 check_sandbox.py

A probe adds a value to the built-in string library. That works in a normal state and
fails in a sandboxed one, whose libraries are frozen. The hosts must be built
(python3 bench.py --prepare).
"""

import os
import sys

import bench

PROBES = {
    ".tork": "let ok = pcall({ String.probe = 1 })\nreturn ok ? 1 : 2\n",
    ".luau": "local ok = pcall(function() (string :: any).probe = 1 end)\nreturn ok and 1 or 2\n",
}


def main():
    folder = os.path.join(bench.OUT, "sandbox")
    os.makedirs(folder, exist_ok=True)
    failed = False
    for name in bench.VM_RUNTIMES + bench.AOT_RUNTIMES:
        rt = bench.RUNTIMES[name]
        if rt["ext"] not in PROBES:
            continue
        path = os.path.join(folder, "probe" + rt["ext"])
        with open(path, "w") as f:
            f.write(PROBES[rt["ext"]])
        host, level = rt["build"](), rt["levels"][-1]
        args = ["time", path, str(level)]
        if "compile" in rt:
            host, args = rt["compile"](host, "probe", path, level)["exe"], ["time"]
        got = bench.measure(host, args + rt.get("args", []))["result"]
        frozen = {1: False, 2: True}[int(float(got))]
        ok = frozen == name.endswith("-sandbox")
        failed = failed or not ok
        print("%-20s %-14s %s" % (name, "sandboxed" if frozen else "not sandboxed", "ok" if ok else "WRONG"))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
