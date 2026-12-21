# Tork Benchmarks

[Tork](https://github.com/tork-lang/tork) measured against other languages:
Luau 0.741 and Lua 5.5.1. The gate: Tork is never worse than a compared
language on any metric. Luau is gated; Lua is report-only for now, so its
verdicts are shown in parentheses and never fail a run (`REPORT_ONLY` in
`bench.py`).

The suite stands on its own in [tork-lang/tork-benchmarks](https://github.com/tork-lang/tork-benchmarks):
it finds Tork through `TORK_ROOT` or `--tork-root` (by default, sibling
`../tork`), builds `libtork` and the batteries from there, and writes all
generated files under `build/` (or `--out`). Nothing in Tork reads from this
repository.

## Quick start

Fetch the pinned reference language sources (`luau/src` and `lua/src`, gitignored):

```sh
./scripts/fetch-deps.sh
```

Run benchmarks:

```sh
python3 bench.py                            # all workloads, 15 runs each, Tork against Luau and Lua
python3 bench.py --save                     # also save the Luau and Lua baselines
python3 bench.py --runtimes tork,lua fib    # only some runtimes
python3 bench.py --runs 5 fib nbody
python3 bench.py --micro                    # data-structure micro-benchmarks (all three)
python3 bench.py --front                    # lexer and parser benchmarks (all three)
python3 bench.py --embed                    # C round trip, userdata fields, file I/O, hello world, 30 modules (all three)
python3 bench.py --check                    # tork check against luau-analyze
python3 bench.py --lsp                      # tork lsp against luau-lsp (downloads a pinned release)
```

The type checker and language server modes (`--check`, `--lsp`) compare
Tork with Luau only: Lua has neither.

The first run builds Luau from `luau/src` and Lua from `lua/src` and the
measurement hosts into `build/luau`, `build/lua` and `build/tork`. Results go
to `build/results.json`; `--save` writes
`luau/baseline/luau-0.741-<os>-<arch>.json` and
`lua/baseline/lua-5.5.1-<os>-<arch>.json`, which are tracked.

See the [current results](results.md) for the full 32-workload comparison.

## Layout

One folder per language. Adding a language means adding its folder, with a
host that speaks the protocol of `luau/host.cpp` and its workloads, and a
`RUNTIMES` entry in `bench.py`.

| Path | Contents |
|---|---|
| `bench.py` | the harness and report |
| `micro.h` | the data-structure micro-benchmarks, shared by every micro host |
| `frontgen.py`, `checkgen.py`, `lspgen.py` | generate the equivalent programs in each language for `--front`, `--check` and `--lsp` |
| `AGENTS.md` | the benchmark protocol |
| `tork/` | Tork's hosts: the workload host (`tork_host`, with the batteries registered and a `require` for them), the micro-benchmark and front-end hosts |
| `tork/workloads/<name>.tork` | the Tork version of each workload; returns a checksum of its own work |
| `tork/io/fileio.tork` | file I/O throughput: IO's `FileHandle` through `tork run`; the script times its own work |
| `luau/` | the measurement hosts linked with Luau's VM and compiler |
| `luau/src/` | Luau 0.741's source (not tracked) |
| `luau/workloads/<name>.luau` | the idiomatic Luau version of each workload; each returns a checksum |
| `luau/workloads/geometry.*`, `channels.*`, `logging.*` | for optional Math, Concurrency and Logging: the same code with Luau's `vector` library, channels and groups written over coroutines with `tasks.luau`'s scheduler, an equivalent logger written in Luau |
| `luau/workloads/json.luau` | JSON decode and encode against Foundation, with rxi/json.lua, which bench.py fetches at a pinned release, checks by SHA-256 and prepends in `build/json/` |
| `luau/io/fileio.luau` | file I/O through a FILE binding of the same shape in the Luau host |
| `luau/baseline/` | saved Luau results per machine |
| `luau/parity.md` | how each Luau feature is written in Tork |
| `lua/` | the measurement hosts linked with Lua's library (`host.c`, `micro.c`, `front.c`), and its `CMakeLists.txt` |
| `lua/src/` | Lua 5.5.1's source (not tracked) |
| `lua/workloads/<name>.lua` | the idiomatic Lua version of each workload: the Luau one in Lua's spelling, with `{x, y, z}` tables for vectors (`vectors`, `geometry`) and a byte table with bit operations and `string.pack` for buffers (`buffers`), as Lua has neither type |
| `lua/io/fileio.lua` | file I/O through Lua's own `io` library |
| `lua/baseline/` | saved Lua results per machine |

## Method

- Each host run is one process and prints one JSON line. Modes: `time`
  (run time only), `mem` (counting allocator: peak heap, total allocated,
  live heap after a full collection), `gc` (longest GC step, total GC time),
  `compile` (compile time, compiler peak memory, bytecode size, load time and
  memory), `state` (creation time and memory with libraries opened). Modes
  are separate processes so instrumentation never affects run time. Lua has
  no hook around a collector step, so its GC figures are `-`; its compile
  time is `luaL_loadbuffer` on the source, and its bytecode what `lua_dump`
  writes.
- Memory is counted as bytes requested from the system allocator, including
  allocator pages, for every runtime.
- Compile, load and state times are means over many iterations in one process.
- Luau is built with `LUA_USE_LONGJMP=1`, a configuration its own build
  uses for C hosts: errors go through `setjmp`/`longjmp`, as in Tork and
  Lua. Its default C++ exceptions cost about 5 µs per error on macOS arm64,
  which made `tryfail` measure the C++ runtime rather than Luau.
- Within each workload, runs alternate between the runtimes and levels, so
  drift of the machine (heat, background load) affects all of them alike.
- Luau is measured at `-O1` and `-O2`, Tork at its levels 1 and 2 (level 2
  inlines), Lua at its one level; each runtime's figure for a workload is
  the level with the lower median run time.
- Each metric is the median of `--runs` runs (at least 15 for a gate).
  Noise is the median absolute deviation divided by the median. Above 15%
  for GC pause and GC total time, or 5% for any other metric, the
  measurement is invalid (`NOISY`), unless Tork's median plus its noise is
  below the other median minus that one's noise, which is `ok`.
  Tork within the noise band is
  `watch`; above it is `WORSE`, and the harness exits with failure.
- Size is the text size of the runtime library, and of runtime plus compiler.
- Each runtime's checksum must be the same in every run of a workload (the
  harness checks it); checksums are not compared across languages, whose
  number formatting and precision differ.
- A Tork workload with tasks (`tasks`) returns a function: the host runs
  the task scheduler until no task is ready, then calls it for the
  checksum. Its Luau and Lua versions carry their own scheduler written
  over coroutines.
- `finalizers` gates run time and the compile and load metrics only; its
  heap and GC figures are shown in parentheses and not gated.
  So are `map`'s GC total time and `records`' peak
  heap, and `nbody`'s `alloc_total`.
- `--micro` compares the allocator, strings and tables
  through each runtime's internal functions (no C API on either side), with
  the same work defined once in `micro.h`; the hosts' checksums must
  match. Runs alternate between the runtimes. Results go to
  `build/micro.json`.
- `--front` generates the same random program in Tork, Luau and Lua
  (`frontgen.py`, about 1.5 MB each) and measures Luau's lexer and parser
  (which binds locals) and Lua's lexer and parser (which also generates
  code, in one pass) against Tork's lexer and its parser plus resolver: lexing time per byte and per program, parse time per byte and
  per program, and peak bytes held while parsing (Luau's through a counting
  `operator new`, Tork's and Lua's through their allocators). Each run takes the best of
  5 passes. Results go to `build/front.json`.
- `--embed` measures a call from C into a script
  function that calls a C function (each host's `roundtrip` mode, ns per
  round trip), and running a hello-world file and a generated program of 30
  modules (each requiring the next two, the same tree in every language,
  `build/modules`) with `tork run` and with the `luau` and `lua`
  commands (the fastest of 20 starts per run). Lua reads userdata fields
  through an `__index` C function and does its file I/O through `io`. Results go to
  `build/embed.json`.
- `--check` writes the same typed program of about 10K lines
  in Tork and in Luau (`checkgen.py`; the Luau one in `--!strict`) and
  measures the time and peak memory of `tork check` and `luau-analyze` on
  it. Results go to `build/check.json`.
- `--lsp` writes the same package of about
  10K lines (`lspgen.py`: 20 modules and a main file importing them) and runs
  one session per run with `tork lsp` and with luau-lsp 1.70.1 (fetched once
  into `build/luau-lsp/`): the time to the first hover, hover,
  completion and definition, a hover after an edit of the main file and
  after one of a module it imports (medians of 10 each), and peak memory.
  Results go to `build/lsp.json`.

## Related repositories

- Core language, `libtork`, batteries & toolchain: [tork-lang/tork](https://github.com/tork-lang/tork)
- Website & Playground: [tork-lang.org](https://tork-lang.org) ([tork-lang/tork.github.io](https://github.com/tork-lang/tork.github.io))
- VS Code extension: [tork-lang/tork-vscode](https://github.com/tork-lang/tork-vscode)

## License

Apache License 2.0 — see [LICENSE](LICENSE) and [NOTICE](NOTICE).
