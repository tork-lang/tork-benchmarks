# Tork Benchmarks

This repository measures how fast [Tork](https://github.com/tork-lang/tork) is
next to other languages:

- **Without AOT:** Tork, Luau 0.741 and Lua 5.5.1, all interpreted, on 32 workloads.
- **With AOT:** native Tork executables against Luau native, LuaJIT 2.1 (for
  Lua), Swift, Python and Blood, on 15 workloads.

Both show Tork and Luau with and without their sandbox, which changes some
times a lot. **The results are in [results.md](results.md)**, with the version of
every language and compiler. Tools and
internals are in [results-tools.md](results-tools.md).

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
python3 bench.py                                          # without AOT: Tork, Luau and Lua, 32 workloads, 15 runs
python3 bench.py --aot                                    # with AOT: Tork AOT, Luau native, LuaJIT, Swift, Python, Blood, 15 workloads
python3 bench.py --rerun-noisy                            # measure the noisy workloads of the last run once more (also with --aot)
python3 crosscheck.py                                     # compare the harness with tork run, luau, lua, luajit and tork build --aot
python3 check_sandbox.py                                  # check that each column runs with or without the sandbox, as named
python3 report.py --publish                               # copy the results to data/ and write the reports
python3 bench.py --runs 5 fib nbody                       # some workloads only
python3 bench.py --runtimes tork,lua fib                  # some columns only
python3 bench.py --save                                   # also save the Luau and Lua baselines
python3 bench.py --aot-variants                           # Tork's own AOT builds: default, no loop checks, FTLC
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

`report.py` generates `results.md` and `results-tools.md` from the JSON in
`data/`, which also records the date, machine, commit, tool versions and load;
`report.py --verify` checks that they match.

## Layout

One folder per language. Adding a language means adding its folder, with a
host that speaks the protocol of `luau/host.cpp` and its workloads, and a
`RUNTIMES` entry in `bench.py`.

| Path | Contents |
|---|---|
| `bench.py` | the harness |
| `report.py`, `data/` | writes `results.md` and `results-tools.md`; the published results as JSON |
| `crosscheck.py` | compares the harness with the real commands |
| `micro.h` | the data-structure micro-benchmarks, shared by every micro host |
| `frontgen.py`, `checkgen.py`, `lspgen.py` | generate the equivalent programs in each language for `--front`, `--check` and `--lsp` |
| `AGENTS.md` | the benchmark protocol |
| `tork/` | Tork's hosts: VM workload host (`tork_host`), AOT host (`aot_host.c`), micro-benchmark and front-end hosts |
| `tork/workloads/<name>.tork` | the 32 workloads without AOT; each returns a checksum of its own work |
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
- Tork, Luau, Tork AOT and Luau native are measured twice: not sandboxed, and
  sandboxed (`tk_sandbox`, `luaL_sandbox`), where a script has its own
  environment over frozen globals. Both interpreters need the sandbox for
  their fast builtins. The `luau` command always uses it; `tork run` and the
  executables of `tork build --aot` do not today. Compare columns with the
  same setting.
- Heap metrics are bytes requested from the system allocator, including
  allocator pages, for the runtimes whose host can count them. `peak_rss` is
  the peak resident memory of the whole process, measured for every runtime.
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
- Run time is the median of `--runs` runs (15 for published results) after one
  uncounted warm-up; memory and GC metrics of 3.
  Noise is the median absolute deviation divided by the median. Above 15%
  for GC pause and GC total time, or 5% for any other metric, the
  measurement is invalid (`NOISY`), unless Tork's median plus its noise is
  below the other median minus that one's noise, which is `ok`.
  Tork within the noise band is
  `watch`; above it is `WORSE`. These words appear only in the terminal, and
  never make a run fail.
- Size is the text size of the runtime library, and of runtime plus compiler.
- Every language and level must return the same value for a workload, or the
  harness stops. `CHECKSUM_EXCEPTIONS` in `bench.py` lists the three
  differences allowed, all in Lua, with their reasons.
- A Tork workload with tasks (`tasks`) returns a function: the host runs
  the task scheduler until no task is ready, then calls it for the
  checksum. Its Luau and Lua versions carry their own scheduler written
  over coroutines.
- The heap and GC figures of `finalizers` are shown in parentheses.
  So are `map`'s GC total time and `records`' peak
  heap, and `nbody`'s `alloc_total`.
- `--aot` runs the 15-workload cross-language suite (`fib`, `loops`, `mandelbrot`,
  `matmul`, `nbody`, `nbody_struct`, `particles`, `spectralnorm`, `fannkuch`,
  `binarytrees`, `array`, `map`, `strings`, `classes`, `sort`) comparing
  each language in its fastest build:
  - `tork-aot`: what `tork build --aot -O 2` does: `cc -O3` for the generated
    C, `-O2` for the runtime. `make all` always runs first in Tork, so the
    build is never stale
  - `luau-native`: CMake Release (`-O3`), `Luau.CodeGen`, `-O2`, with the
    annotated `--!native` versions in `luau/aot_workloads/`
  - `luajit`: LuaJIT 2.1 static build with its JIT compiler (`-O3` default)
  - `swift`: `swiftc -O -whole-module-optimization`
  - `blood`: `BLOOD_CPU=native blood build --release --opt 3 --lto thin`,
    with a new database for each build so its cache does not hide the compile time
  - `python`: `python3 -O`
  - `tork`: the interpreter, as a control: it must take the same time here as
    in the other suite

  Compile time gets 3 runs. Optional toolchains (`swift`, `blood`, FTLC) are
  skipped if absent unless named in `--runtimes`.
- `crosscheck.py` runs the unchanged workloads through the real commands,
  taking turns with the hosts, and lists differences above 10%. AOT
  executables are timed as whole processes, because a clock read inside the
  script changes the code the compiler makes.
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
