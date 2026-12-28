#!/usr/bin/env python3
"""Measurement host for CPython, speaking the tork-benchmarks JSON protocol.

    python3 python/host.py time    <file> <O>
    python3 python/host.py mem     <file> <O>
    python3 python/host.py gc      <file> <O>
    python3 python/host.py compile <file> <O>
    python3 python/host.py state
"""
import gc
import importlib.util
import json
import os
import platform
import resource
import sys
import time


def load_mod(path):
    spec = importlib.util.spec_from_file_location("bench_workload", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def peak_rss():
    ru = resource.getrusage(resource.RUSAGE_SELF)
    return int(ru.ru_maxrss) if platform.system() == "Darwin" else int(ru.ru_maxrss) * 1024


def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "state":
        print(json.dumps({"state_ns": None, "state_bytes": peak_rss()}))
        return
    if len(sys.argv) < 3:
        sys.exit("usage: host.py time|mem|gc|compile <file> [O] | state")
    mode = sys.argv[1]
    path = sys.argv[2]

    if mode == "compile":
        src = open(path, "rb").read()
        t0 = time.perf_counter_ns()
        code = None
        for _ in range(100):
            code = compile(src, path, "exec")
        t1 = time.perf_counter_ns()
        import marshal
        bc = marshal.dumps(code)
        print(json.dumps({
            "compile_ns": (t1 - t0) // 100,
            "compile_peak": None,
            "bytecode_size": len(bc),
            "load_ns": None,
            "load_bytes": None,
        }))
        return

    mod = load_mod(path)
    if mode == "time":
        t0 = time.perf_counter_ns()
        res = str(mod.run())
        t1 = time.perf_counter_ns()
        print(json.dumps({"run_ns": t1 - t0, "result": res}))
    elif mode == "mem":
        res = str(mod.run())
        gc.collect()
        print(json.dumps({
            "heap_peak": peak_rss(),
            "alloc_total": None,
            "heap_live": None,
            "result": res,
        }))
    elif mode == "gc":
        gc_total = 0
        gc_max = 0
        t_start = [0]

        def cb(phase, _info):
            nonlocal gc_total, gc_max
            if phase == "start":
                t_start[0] = time.perf_counter_ns()
            else:
                d = time.perf_counter_ns() - t_start[0]
                gc_total += d
                if d > gc_max:
                    gc_max = d

        gc.callbacks.append(cb)
        res = str(mod.run())
        gc.callbacks.remove(cb)
        print(json.dumps({"gc_pause_max_ns": gc_max, "gc_total_ns": gc_total, "result": res}))
    else:
        sys.exit("unknown mode %s" % mode)


if __name__ == "__main__":
    main()
