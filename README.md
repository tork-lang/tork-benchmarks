# Tork Benchmarks

[Tork](https://github.com/tork-lang/tork) measured against other languages:
Luau 0.741, Lua 5.5.1, Luau Native (`Luau.CodeGen`), LuaJIT 2.1, Swift,
Python, and Blood. The VM gate (`python3 bench.py`) fails when
Tork VM is worse than Luau VM on any gated metric, which it is today in the
places [results.md](results.md) lists; Lua and all AOT / native / JIT
comparisons (`--aot` or `--runtimes`) are report-only (`REPORT_ONLY` in
`bench.py`).

The suite stands on its own in [tork-lang/tork-benchmarks](https://github.com/tork-lang/tork-benchmarks):
it finds Tork through `TORK_ROOT` or `--tork-root` (by default, sibling
`../tork`), builds `libtork` and the batteries from there, and writes all
generated files under `build/` (or `--out`). Nothing in Tork reads from this
repository.

## Quick start

One-command turnkey setup — checks host tools, downloads all pinned reference
sources and prebuilt toolchains (`luau/src`, `lua/src`, `luajit/src`,
`blood/toolchain`, `ftlc/toolchain`, all gitignored), builds Tork, and compiles every
measurement host into `build/`:

```sh
./scripts/prepare.sh
```

(Or fetch dependencies only via `./scripts/fetch-deps.sh`; supports `--force`
and `--only luau,lua,luajit,blood,ftlc`.)

Run benchmarks:

```sh
python3 bench.py                                          # VM gate: all 32 workloads, 15 runs, Tork VM vs Luau & Lua
python3 bench.py --aot                                    # AOT suite: 15 cross-language workloads (Tork AOT vs VM, Luau Native, LuaJIT, Swift, Python, Blood)
python3 bench.py --rerun-noisy                            # measure the noisy workloads of the last run once more (also with --aot)
python3 report.py --publish                               # copy the results to data/ and write the results*.md files
python3 bench.py --runtimes tork-aot,tork,luau-native,luajit --subject tork-aot  # all 32 VM workloads + AOT comparisons
python3 bench.py --save                                   # also save the Luau and Lua baselines
python3 bench.py --runtimes tork,lua fib                  # only some runtimes
python3 bench.py --runs 5 fib nbody
python3 bench.py --micro                                  # data-structure micro-benchmarks (all three)
python3 bench.py --front                                  # lexer and parser benchmarks (all three)
python3 bench.py --embed                                  # C round trip, userdata fields, file I/O, hello world, 30 modules (all three)
python3 bench.py --check                                  # tork check against luau-analyze
python3 bench.py --lsp                                    # tork lsp against luau-lsp (downloads a pinned release)
```

The type checker and language server modes (`--check`, `--lsp`) compare
Tork with Luau only: Lua has neither.

The first run builds Luau from `luau/src`, Lua from `lua/src`, LuaJIT from
`luajit/src`, and the measurement hosts into `build/`. VM results go to
`build/results.json`; `--aot` writes `build/results-aot.json`. `--save` writes
`luau/baseline/luau-0.741-<os>-<arch>.json` and
`lua/baseline/lua-5.5.1-<os>-<arch>.json`, which are tracked.

The published results are [results.md](results.md) (32 VM workloads),
[results-aot.md](results-aot.md) (15 AOT workloads) and
[results-tools.md](results-tools.md) (the other modes). `report.py` generates
them from the JSON in `data/`, which also records the date, machine, commit,
tool versions and load; `report.py --verify` checks that they match.

## Layout

One folder per language. Adding a language means adding its folder, with a
host that speaks the protocol of `luau/host.cpp` and its workloads, and a
`RUNTIMES` entry in `bench.py`.

| Path | Contents |
|---|---|
| `bench.py` | the harness |
| `report.py`, `data/` | writes the `results*.md` files; the published results as JSON |
| `micro.h` | the data-structure micro-benchmarks, shared by every micro host |
| `frontgen.py`, `checkgen.py`, `lspgen.py` | generate the equivalent programs in each language for `--front`, `--check` and `--lsp` |
| `AGENTS.md` | the benchmark protocol |
| `tork/` | Tork's hosts: VM workload host (`tork_host`), AOT host (`aot_host.c`), micro-benchmark and front-end hosts |
| `tork/workloads/<name>.tork` | the 32 VM-gate workloads; each returns a checksum of its own work |
| `tork/aot_workloads/<name>.tork` | 4 extra compute & game-loop workloads (`mandelbrot`, `matmul`, `nbody_struct`, `particles`) using `struct` value types and `@forbid(Alloc)` |
| `tork/io/fileio.tork` | file I/O throughput: IO's `FileHandle` through `tork run`; the script times its own work |
| `luau/` | measurement hosts linked with Luau's VM, compiler, and `Luau.CodeGen` (`luau_host` and `luau_native_host`) |
| `luau/src/` | Luau 0.741's source (not tracked) |
| `luau/workloads/<name>.luau`, `luau/aot_workloads/` | the idiomatic Luau versions; each returns a checksum. `aot_workloads/` also has annotated `--!native` copies of 11 workloads, used only by `luau-native` |
| `luau/workloads/geometry.*`, `channels.*`, `logging.*` | for optional Math, Concurrency and Logging: the same code with Luau's `vector` library, channels and groups written over coroutines with `tasks.luau`'s scheduler, an equivalent logger written in Luau |
| `luau/workloads/json.luau` | JSON decode and encode against Foundation, with rxi/json.lua, which bench.py fetches at a pinned release, checks by SHA-256 and prepends in `build/json/` |
| `luau/io/fileio.luau` | file I/O through a FILE binding of the same shape in the Luau host |
| `luau/baseline/` | saved Luau results per machine |
| `luau/parity.md` | how each Luau feature is written in Tork |
| `lua/` | measurement hosts linked with Lua 5.5.1 (`host.c`, `micro.c`, `front.c`), `workloads/`, `aot_workloads/`, and `baseline/` |
| `lua/src/` | Lua 5.5.1's source (not tracked) |
| `luajit/` | LuaJIT 2.1 measurement host (`host.c`) + LuaJIT FFI override for `buffers.lua`; reuses `lua/workloads/` and `lua/aot_workloads/` |
| `luajit/src/` | LuaJIT 2.1 source at pinned commit (not tracked) |
| `swift/` | Swift release harness (`harness.swift`) and 15 idiomatic reference workloads (`workloads/*.swift`) compiled with `swiftc -O -whole-module-optimization` |
| `python/` | CPython host (`host.py`, run with `python3 -O`) and 15 idiomatic reference workloads (`workloads/*.py`) |
| `blood/` | Blood `v0.0.24` package (`package.blood`, `harness.blood`) and 15 idiomatic reference workloads (`workloads/*.blood`) compiled with `BLOOD_CPU=native blood build --release --opt 3 --lto thin` |
| `blood/toolchain/` | pinned prebuilt Blood `v0.0.24` binary and `std-store` fetched by `scripts/fetch-deps.sh` (not tracked; override with `--blood-bin` or `$BLOOD_BIN`) |
| `ftlc/toolchain/` | prebuilt FTLC compiler fetched by `scripts/fetch-deps.sh` for `tork-aot-ftlc` (not tracked; override with `--ftlc-bin` or `$FTLC_BIN`) |
| `scripts/` | `fetch-deps.sh` (downloads & SHA-256 verifies pinned runtimes) and `prepare.sh` (full turnkey environment setup) |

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
- Tork's and Luau's workloads run sandboxed (`tk_sandbox`, `luaL_sandbox`),
  with their own environment over frozen globals. Both VMs need that for
  their fast builtins and cached globals. The `luau` command always runs
  scripts this way; `tork run` does not today.
- Heap metrics are bytes requested from the system allocator, including
  allocator pages, for the runtimes whose host can count them. `peak_rss` is
  the peak resident memory of the whole process, measured for every runtime
  and never gated.
- A process above 4 GB, or running for more than 2 minutes (15 for a
  compiler), is stopped and the run fails. Builds use at most 4 jobs.
- Compile, load and state times are means over many iterations in one process.
- Luau is built with `LUA_USE_LONGJMP=1`, a configuration its own build
  uses for C hosts: errors go through `setjmp`/`longjmp`, as in Tork and
  Lua. Its default C++ exceptions cost about 5 µs per error on macOS arm64,
  which made `tryfail` measure the C++ runtime rather than Luau.
- Within each workload, runs alternate between the runtimes and levels, so
  drift of the machine (heat, background load) affects all of them alike.
  Each run starts with the next one, so none always goes first.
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
- Every language and level must return the same value for a workload, or the
  harness stops. `CHECKSUM_EXCEPTIONS` in `bench.py` lists the three
  differences allowed, all in Lua, with their reasons.
- A Tork workload with tasks (`tasks`) returns a function: the host runs
  the task scheduler until no task is ready, then calls it for the
  checksum. Its Luau and Lua versions carry their own scheduler written
  over coroutines.
- `finalizers` gates run time and the compile and load metrics only; its
  heap and GC figures are shown in parentheses and not gated.
  So are `map`'s GC total time and `records`' peak
  heap, and `nbody`'s `alloc_total`.
- `--aot` runs the 15-workload cross-language suite (`fib`, `loops`, `mandelbrot`,
  `matmul`, `nbody`, `nbody_struct`, `particles`, `spectralnorm`, `fannkuch`,
  `binarytrees`, `array`, `map`, `strings`, `classes`, `sort`) comparing
  `tork-aot` against the other runtimes, each in its fastest release
  configuration:
  - `tork-aot`: what `tork build --aot -O 2` does: `cc -O3` for the generated
    C, `-O2` for the runtime. `make all` always runs first in Tork, so the
    build is never stale
  - `tork-aot-nochecks`: the same with `--interrupts=off`, which leaves out
    the interrupt checks in loops
  - `tork-aot-ftlc`: the generated C compiled by FTLC
  - `tork`: CMake Release (`-O3`), faster of `-O1` / `-O2`
  - `luau-native`: CMake Release (`-O3`), `Luau.CodeGen`, `-O2`, with the
    annotated `--!native` versions in `luau/aot_workloads/`
  - `luajit`: LuaJIT 2.1 static build with its JIT compiler (`-O3` default)
  - `swift`: `swiftc -O -whole-module-optimization`
  - `blood`: `BLOOD_CPU=native blood build --release --opt 3 --lto thin`,
    with a new database for each build so its cache does not hide the compile time
  - `python`: `python3 -O`

  AOT programs run as `tork build --aot` makes them, which is not sandboxed.
  Run time gets `--runs` runs, memory and compile time 3; the report prints
  the real counts. Optional toolchains (`swift`, `blood`, FTLC) are skipped
  if absent unless named in `--runtimes`.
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
