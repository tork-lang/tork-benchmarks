# Blood Reference Benchmarks

Idiomatic [Blood](https://github.com/anomalyco/blood) (`v0.0.24`) reference
implementations of the 15 cross-language AOT benchmark workloads.

- Each workload lives in `workloads/<name>.blood` under `namespace bench.<name>`
  with a `pub fn main()` entrypoint that delegates to `bench.harness.run`.
- `harness.blood` speaks the same `time | mem | gc` JSON protocol as all other
  benchmark hosts using `std.perf.now_ns()`, `std.perf.heap_bytes()`, and
  `std.perf.heap_allocs()`.
- `scripts/fetch-deps.sh` downloads the pinned prebuilt Blood archive +
  `std-store` into `blood/toolchain/` (gitignored).
- `bench.py` compiles each workload in release mode (`blood build --release
  --opt 3 --lto thin`) with `--db build/blood/db-bench` (new for each build) so nothing is written outside `build/`.
