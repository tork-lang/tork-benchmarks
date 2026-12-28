# benchmarks: agent instructions

The benchmark suite measures Tork against other languages, one folder per
language. Its gate: no benchmark may show
Tork worse than a compared language on any metric (time, memory, GC,
compiler, loader, state, size). It stands on its own, so it can move to its
own repository: it reaches Tork only through
`TORK_ROOT`, and nothing in Tork reads from it.

## Protocol

- Reference: Luau 0.741 built from `luau/src` in Release mode with
  `LUA_USE_LONGJMP=1` (errors through `setjmp`/`longjmp`, as Tork and Lua
  raise them, instead of C++ exceptions), the faster of
  `-O1` and `-O2`, against the faster of Tork's two levels; its interpreter. Lua 5.5.1 built from `lua/src` with its makefile's
  flags (`-O2`, C99), at its one compiler level; report-only for now
  (`REPORT_ONLY` in `bench.py`).
- Each measurement is the median of at least 15 runs on an idle machine.
  Report the run-to-run noise per metric (valid up to 15% for GC times, 5%
  otherwise). A result inside the noise band is equal and
  marked "watch"; above it, the change fails.
- Results are published only through `report.py`: never edit a `results*.md`
  file or copy a number by hand. `--rerun-noisy` replaces a noisy result once,
  whether the new one is better or worse.
- Every metric is measured. A workload becomes a permanent gate once
  its feature exists.
- Each language's version of a workload does the same work with idiomatic
  code and returns the same value. Never tune a workload to favour Tork; in
  particular, no version pre-sizes a collection unless all do.

## Rules

- Generated files go under `build/` (or `--out`), never next to sources.
- No path outside this repository except through `TORK_ROOT` (or `--tork-root`, default `../tork`).
- Reference language sources live in `<lang>/src` (gitignored; fetched via `scripts/fetch-deps.sh`) and are never committed or linked into Tork.
- Weakening or deleting a gate to make a change pass is forbidden.
