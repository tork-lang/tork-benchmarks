# benchmarks: agent instructions

The suite measures Tork against other languages, one folder per language. Its
purpose is two correct comparisons: Tork, Luau and Lua without AOT, and Tork
AOT against Luau native, LuaJIT, Swift, Python and Blood. Being right matters
more than being ahead: a result where Tork is slower is a normal result.
The suite reaches Tork only through `TORK_ROOT`, and nothing in Tork reads from it.

## Protocol

- Reference: Luau 0.741 built from `luau/src` in Release mode with
  `LUA_USE_LONGJMP=1` (errors through `setjmp`/`longjmp`, as Tork and Lua
  raise them, instead of C++ exceptions), the faster of
  `-O1` and `-O2`, against the faster of Tork's two levels; its interpreter. Lua 5.5.1 built from `lua/src` with its makefile's
  flags (`-O2`, C99), at its one compiler level.
- Each measurement is the median of at least 15 runs on an idle machine.
  Report the run-to-run noise per metric (valid up to 15% for GC times, 5%
  otherwise). A result inside the noise band is equal.
- Results are published only through `report.py`: never edit a `results*.md`
  file or copy a number by hand. `--rerun-noisy` replaces a noisy result once,
  whether the new one is better or worse.
- Each language's version of a workload does the same work with idiomatic
  code and returns the same value. Never tune a workload to favour Tork; in
  particular, no version pre-sizes a collection unless all do.

## Rules

- Generated files go under `build/` (or `--out`), never next to sources.
- No path outside this repository except through `TORK_ROOT` (or `--tork-root`, default `../tork`).
- Reference language sources live in `<lang>/src` (gitignored; fetched via `scripts/fetch-deps.sh`) and are never committed or linked into Tork.
- Never weaken a check to make a result look better: not the checksums, the
  noise limits, `crosscheck.py` or `check_sandbox.py`.
- Say with every number whether it is interpreted or AOT, and sandboxed or not.
