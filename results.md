# Benchmark results: Tork, Luau and Lua

Measured 2026-12-20 on Apple M1 Max (macOS arm64),
**15 samples per timing/memory metric and configuration**. Code size is read
from the fresh build archives. Tork `0.1.1-dev` (working tree on `205cc25`),
Luau 0.741 and Lua 5.5.1 run interpreted. Tork and Luau each select the compiler
level with the lower median execution time (O1 or O2); Lua uses its single level (`0` is the harness placeholder; its C library uses `-O2`).
Hosts use CMake Release flags; Luau uses `LUA_USE_LONGJMP=1`.

Noise is median absolute deviation divided by median. Noise above 5% (15% for
GC timings) is inconclusive under the strict validity rule. The existing harness
can still return `ok` for clearly separated noise bands; that does not make the
individual noisy measurement precise. Lua remains report-only, and existing
per-workload gate exclusions remain unchanged. The full performance gate is not met
(329 `ok`, 9 `WORSE`, 1 `watch`, 9 `NOISY` against Luau across all 32 workloads, state and size).
See the [benchmark protocol](README.md) for methodology, noise thresholds, and gate rules.

## Execution time

Milliseconds, lower is better. Noise is shown separately for each language.

| Workload | Tork | Noise | Luau | Noise | Lua | Noise |
|---|---:|---:|---:|---:|---:|---:|
| alloc | 265.442 | 1.11% | 276.349 | 1.19% | 588.498 | 1.21% |
| array | 274.234 | 0.59% | 461.009 | 0.53% | 577.890 | 1.04% |
| binarytrees | 335.597 | 0.82% | 369.560 | 0.95% | 718.336 | 0.72% |
| buffers | 108.622 | 1.94% | 125.909 | 0.69% | 249.730 | 0.90% |
| builtins | 380.638 | 0.41% | 524.423 | 0.34% | 485.604 | 1.24% |
| calls | 135.998 | 1.32% | 138.586 | 0.47% | 353.043 | 0.33% |
| channels | 28.147 | 0.57% | 37.067 | 0.91% | 48.827 | 1.22% |
| classes | 304.867 | 0.80% | 475.606 | 0.69% | 719.670 | 1.18% |
| closures | 120.516 | 0.70% | 133.098 | 0.79% | 319.839 | 0.66% |
| coroutines | 185.230 | 0.39% | 224.176 | 0.14% | 378.135 | 0.81% |
| dispatch | 111.017 | 0.29% | 305.051 | 0.68% | 257.907 | 0.30% |
| fannkuch | 163.747 | 0.20% | 243.248 | 0.38% | 199.290 | 0.58% |
| fib | 148.000 | 0.57% | 209.961 | 0.38% | 210.905 | 1.23% |
| finalizers | 28.911 | 1.12% | 32.971 | 0.81% | 54.411 | 2.19% |
| geometry | 23.482 | 0.40% | 47.511 | 0.91% | 249.669 | 0.38% |
| json | 12.679 | 0.85% | 151.077 | 0.27% | 169.202 | 0.80% |
| logging | 46.826 | 0.90% | 65.501 | 0.68% | 99.327 | 2.10% |
| loops | 243.442 | 0.24% | 306.894 | 0.10% | 325.209 | 0.36% |
| map | 224.207 | 0.37% | 259.054 | 0.82% | 290.136 | 2.41% |
| methods | 373.034 | 0.13% | 392.068 | 1.04% | 507.571 | 2.60% |
| named | 611.110 | 0.14% | 718.162 | 0.14% | 2124.500 | 0.26% |
| nbody | 525.532 | 0.34% | 533.262 | 0.25% | 743.638 | 1.53% |
| operators | 419.013 | 0.95% | 640.382 | 0.26% | 1060.523 | 0.78% |
| patterns | 107.021 | 0.29% | 110.480 | 0.25% | 124.866 | 0.49% |
| records | 253.122 | 0.54% | 278.914 | 2.04% | 370.087 | 0.94% |
| sort | 382.397 | 0.56% | 412.057 | 0.59% | 750.948 | 0.27% |
| spectralnorm | 263.738 | 0.77% | 271.246 | 0.33% | 558.951 | 0.38% |
| strings | 237.281 | 0.55% | 253.307 | 0.51% | 368.974 | 0.35% |
| tasks | 25.315 | 1.11% | 44.181 | 1.01% | 69.157 | 1.11% |
| tryfail | 20.865 | 1.52% | 78.622 | 0.40% | 132.566 | 0.45% |
| trysuccess | 34.562 | 1.58% | 219.614 | 1.36% | 190.078 | 1.22% |
| vectors | 13.394 | 0.72% | 14.718 | 0.91% | 155.208 | 0.32% |

JSON uses Tork's C-backed Foundation implementation; Luau and Lua carry
rxi/json.lua. Lua uses tables for vector and buffer equivalents. Timings with
noise above 5% are inconclusive, regardless of the displayed median.

## Standard state and code size

Sizes are KiB (1024 bytes). State memory counts allocator-requested bytes,
including reserved pages, and is distinct from live `tk_totalbytes` heap.
State time includes creation, opening the standard libraries and destruction.
The standard runtime excludes optional batteries.

| Metric | Tork | Luau | Lua |
|---|---:|---:|---:|
| Runtime text (KiB) | 251.10 | 250.87 | 169.54 |
| Runtime and compiler text (KiB) | 482.37 | 754.85 | 217.19 |
| State memory (KiB) | 112.87 | 248.61 | 18.38 |
| State create/open/close (us) | 20.33 | 19.24 | 25.62 |
| State-cycle noise | 0.98% | 1.21% | 0.70% |

## Suite footprint

Bytecode and allocated bytes sum the selected medians of all 32 workloads;
peak heap is the largest workload median, rather than simultaneous execution.
Allocated bytes include memory released during execution, not just live heap.

| Metric | Unit | Tork | Luau | Lua |
|---|---|---:|---:|---:|
| Bytecode, all 32 workloads | KiB | 17.53 | 36.92 | 41.54 |
| Highest workload peak heap | MiB | 83.38 | 102.34 | 61.92 |
| Allocated across 32 workloads | MiB | 1117.45 | 2512.66 | 5101.01 |

## Per-workload size and memory

Bytecode includes debug information; peak heap includes the state. Sizes are KiB.

| Workload | Bytecode Tork | Bytecode Luau | Bytecode Lua | Peak heap Tork | Peak heap Luau | Peak heap Lua |
|---|---:|---:|---:|---:|---:|---:|
| alloc | 0.26 | 0.27 | 0.33 | 1980.38 | 3284.34 | 2156.98 |
| array | 0.20 | 0.26 | 0.43 | 33923.73 | 49464.52 | 32275.77 |
| binarytrees | 0.41 | 0.45 | 0.62 | 22506.76 | 25048.20 | 18421.18 |
| buffers | 0.61 | 0.66 | 1.57 | 446.77 | 614.54 | 3933.20 |
| builtins | 0.43 | 0.50 | 0.54 | 177.64 | 312.52 | 19.92 |
| calls | 0.16 | 0.20 | 0.34 | 128.84 | 312.52 | 19.88 |
| channels | 0.89 | 5.09 | 4.12 | 823.91 | 929.25 | 188.54 |
| classes | 1.04 | 1.27 | 1.24 | 392.28 | 424.35 | 57.06 |
| closures | 0.24 | 0.25 | 0.36 | 400.31 | 408.38 | 46.35 |
| coroutines | 0.29 | 0.36 | 0.47 | 148.78 | 344.47 | 22.23 |
| dispatch | 0.91 | 0.91 | 1.13 | 148.78 | 392.40 | 21.94 |
| fannkuch | 0.49 | 0.52 | 0.76 | 128.84 | 328.49 | 21.03 |
| fib | 0.13 | 0.16 | 0.21 | 131.75 | 312.52 | 21.96 |
| finalizers | 0.34 | 0.45 | 0.49 | 666.70 | 424.35 | 48.16 |
| geometry | 0.94 | 3.97 | 4.96 | 286.33 | 570.75 | 904.74 |
| json | 0.60 | 8.42 | 7.75 | 1425.79 | 2516.27 | 1355.61 |
| logging | 0.64 | 1.80 | 1.96 | 412.91 | 489.96 | 65.62 |
| loops | 0.19 | 0.25 | 0.34 | 128.84 | 296.54 | 19.51 |
| map | 0.37 | 0.41 | 0.58 | 85378.39 | 104795.02 | 63408.08 |
| methods | 0.46 | 0.54 | 0.56 | 128.84 | 392.40 | 20.90 |
| named | 0.25 | 0.34 | 0.40 | 132.81 | 440.33 | 46.52 |
| nbody | 1.59 | 1.65 | 2.22 | 173.67 | 409.88 | 25.57 |
| operators | 1.08 | 1.48 | 1.15 | 387.23 | 488.26 | 54.63 |
| patterns | 0.66 | 0.66 | 0.88 | 1190.39 | 1821.21 | 928.45 |
| records | 1.22 | 1.36 | 1.55 | 35843.26 | 37725.38 | 32277.40 |
| sort | 0.46 | 0.52 | 0.64 | 22038.16 | 28875.07 | 20093.44 |
| spectralnorm | 0.86 | 0.91 | 1.11 | 201.20 | 388.57 | 53.60 |
| strings | 0.45 | 0.51 | 0.66 | 6965.22 | 7784.59 | 4217.44 |
| tasks | 0.47 | 1.72 | 1.72 | 7758.91 | 8689.05 | 6766.01 |
| tryfail | 0.11 | 0.19 | 0.28 | 128.84 | 312.52 | 19.69 |
| trysuccess | 0.13 | 0.17 | 0.26 | 128.84 | 312.52 | 19.64 |
| vectors | 0.64 | 0.67 | 1.91 | 236.67 | 344.52 | 913.60 |

## Remaining gate items (15-sample workload run)

Against Luau, the 9 `WORSE` items in the workload/state/size matrix are:
total allocation for `builtins`, `coroutines`, `geometry`, `spectralnorm` and
`vectors`; `channels` total GC time; `dispatch` bytecode size; state
create/open/close time (`20.33 us` vs `19.24 us`); and runtime machine code size
(`251.10 KiB` vs `250.87 KiB`). The 9 `NOISY` items are `gc_pause_max_ns` on 8
workloads and `gc_total_ns` on `geometry`.

Run `python3 bench.py --runs 15` (or `--runs 100`) for a new workload comparison;
run each of `--micro`, `--front`, `--embed`, `--check`, `--lsp` with the same
sample count for the remaining modes.
