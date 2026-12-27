# Tork AOT Cross-Language Benchmark Results

- **Machine:** Apple M1 Max (`darwin-arm64`)
- **Samples:** 15 interleaved runs per mode (median reported)
- **Subject:** `tork-aot`
- **Runtimes:** `tork-aot`, `tork-aot-ftlc`, `tork`, `luau-native`, `luajit`, `swift`, `python`, `blood`
- **Optimization flags (max release per runtime):** `tork-aot` (`tork build --aot -O 2 --strip --interrupts=off` + `cc -std=c99 -O3 -mcpu=native`), `tork-aot-ftlc` (`tork build --aot -O 2 --strip --interrupts=off` + `ftlc -std=c99 -O3`), `tork` (CMake Release, best of `-O1`/`-O2`), `luau-native` (CMake Release, `Luau.CodeGen` + `--!native` `-O2`), `luajit` (LuaJIT 2.1 JIT `-O3` default), `swift` (`swiftc -O -whole-module-optimization`), `python` (`python3 -O`), `blood` (`BLOOD_CPU=native blood build --release --opt 3 --lto thin`)

## Execution Time (ms)

Ratios in parentheses are `other / tork-aot`: values `> 1.0x` mean `tork-aot` is faster; values `< 1.0x` mean the other runtime is faster.

| Workload | `tork-aot` | `tork-aot-ftlc` | `tork` | `luau-native` | `luajit` | `swift` | `python` | `blood` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `fib` | 9.71 ms | 4.79 ms (0.49x) | 149.98 ms (15.44x) | 101.15 ms (10.42x) | 22.26 ms (2.29x) | 16.37 ms (1.69x) | 390.15 ms (40.17x) | 13.78 ms (1.42x) |
| `loops` | 44.64 ms | 53.67 ms (1.20x) | 243.87 ms (5.46x) | 148.60 ms (3.33x) | 64.49 ms (1.44x) | 46.89 ms (1.05x) | 1218.45 ms (27.30x) | 46.15 ms (1.03x) |
| `mandelbrot` | 56.90 ms | 58.26 ms (1.02x) | 391.98 ms (6.89x) | 194.56 ms (3.42x) | 74.75 ms (1.31x) | 56.35 ms (0.99x) | 1858.31 ms (32.66x) | 57.28 ms (1.01x) |
| `matmul` | 77.63 ms | 115.97 ms (1.49x) | 139.33 ms (1.79x) | 135.52 ms (1.75x) | 11.73 ms (0.15x) | 5.59 ms (0.07x) | 382.55 ms (4.93x) | 1.32 ms (0.02x) |
| `nbody` | 21.72 ms | 29.32 ms (1.35x) | 519.16 ms (23.90x) | 522.65 ms (24.06x) | 52.95 ms (2.44x) | 34.80 ms (1.60x) | 2657.10 ms (122.31x) | 18.97 ms (0.87x) |
| `nbody_struct` | 21.63 ms | 30.39 ms (1.40x) | 664.69 ms (30.73x) | 482.63 ms (22.31x) | 44.62 ms (2.06x) | 20.49 ms (0.95x) | 1892.93 ms (87.52x) | 18.83 ms (0.87x) |
| `particles` | 15.28 ms | 14.58 ms (0.95x) | 284.55 ms (18.62x) | 120.82 ms (7.91x) | 36.22 ms (2.37x) | 8.00 ms (0.52x) | 495.67 ms (32.44x) | 7.66 ms (0.50x) |
| `spectralnorm` | 13.45 ms | 13.56 ms (1.01x) | 272.68 ms (20.27x) | 50.78 ms (3.77x) | 16.67 ms (1.24x) | 13.50 ms (1.00x) | 1672.66 ms (124.34x) | 13.08 ms (0.97x) |
| `fannkuch` | 103.35 ms | 142.21 ms (1.38x) | 160.06 ms (1.55x) | 107.16 ms (1.04x) | 27.26 ms (0.26x) | 14.54 ms (0.14x) | 406.49 ms (3.93x) | 12.13 ms (0.12x) |
| `binarytrees` | 228.72 ms | 271.13 ms (1.19x) | 337.42 ms (1.48x) | 305.13 ms (1.33x) | 263.92 ms (1.15x) | 228.77 ms (1.00x) | 475.25 ms (2.08x) | 67.23 ms (0.29x) |
| `array` | 41.05 ms | 47.38 ms (1.15x) | 275.21 ms (6.70x) | 461.07 ms (11.23x) | 83.87 ms (2.04x) | 30.52 ms (0.74x) | 1047.10 ms (25.51x) | 17.54 ms (0.43x) |
| `map` | 129.22 ms | 140.68 ms (1.09x) | 242.93 ms (1.88x) | 280.89 ms (2.17x) | 135.34 ms (1.05x) | 121.73 ms (0.94x) | 358.88 ms (2.78x) | 46.73 ms (0.36x) |
| `strings` | 39.70 ms | 31.19 ms (0.79x) | 246.31 ms (6.20x) | 265.33 ms (6.68x) | 160.59 ms (4.05x) | 527.03 ms (13.28x) | 195.79 ms (4.93x) | 33.81 ms (0.85x) |
| `classes` | 2.02 ms | 1.57 ms (0.78x) | 308.91 ms (152.70x) | 473.49 ms (234.05x) | 143.80 ms (71.08x) | 1.60 ms (0.79x) | 581.69 ms (287.54x) | 1.80 ms (0.89x) |
| `sort` | 87.79 ms | 78.80 ms (0.90x) | 397.92 ms (4.53x) | 386.23 ms (4.40x) | 571.64 ms (6.51x) | 99.05 ms (1.13x) | 385.77 ms (4.39x) | 133.12 ms (1.52x) |
| **Geo-mean ratio** | **1.00x** | **1.04x** | **8.01x** | **6.20x** | **1.87x** | **0.87x** | **19.77x** | **0.52x** |

## Peak Memory (Heap / RSS)

| Workload | `tork-aot` | `tork-aot-ftlc` | `tork` | `luau-native` | `luajit` | `swift` | `python` | `blood` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `fib` | 132.8 KB | 132.8 KB | 131.7 KB | 312.5 KB | 1952.0 KB | 1520.0 KB | 22912.0 KB | 1520.0 KB |
| `loops` | 128.8 KB | 128.8 KB | 128.8 KB | 296.5 KB | 1936.0 KB | 5680.0 KB | 22832.0 KB | 1520.0 KB |
| `mandelbrot` | 132.8 KB | 132.8 KB | 128.8 KB | 360.4 KB | 1952.0 KB | 1536.0 KB | 22800.0 KB | 1520.0 KB |
| `matmul` | 2007.8 KB | 2007.8 KB | 2003.8 KB | 2251.4 KB | 3840.0 KB | 6704.0 KB | 26176.0 KB | 2496.0 KB |
| `nbody` | 173.7 KB | 173.7 KB | 173.7 KB | 409.9 KB | 2064.0 KB | 5696.0 KB | 22720.0 KB | 1504.0 KB |
| `nbody_struct` | 179.0 KB | 179.0 KB | 179.3 KB | 409.9 KB | 2064.0 KB | 5712.0 KB | 22896.0 KB | 1504.0 KB |
| `particles` | 341.8 KB | 341.8 KB | 2228.1 KB | 2370.0 KB | 3824.0 KB | 6080.0 KB | 24080.0 KB | 1856.0 KB |
| `spectralnorm` | 175.1 KB | 175.1 KB | 201.2 KB | 388.6 KB | 1984.0 KB | 5712.0 KB | 22816.0 KB | 1552.0 KB |
| `fannkuch` | 132.8 KB | 132.8 KB | 128.8 KB | 328.5 KB | 2032.0 KB | 1616.0 KB | 22736.0 KB | 1520.0 KB |
| `binarytrees` | 22522.7 KB | 22522.7 KB | 22506.8 KB | 24233.8 KB | 36720.0 KB | 5696.0 KB | 26224.0 KB | 2576.0 KB |
| `array` | 128.8 KB | 128.8 KB | 33923.7 KB | 49464.5 KB | 84128.0 KB | 25008.0 KB | 135296.0 KB | 16800.0 KB |
| `map` | 33539.6 KB | 33539.6 KB | 85378.4 KB | 104795.0 KB | 80240.0 KB | 25664.0 KB | 85648.0 KB | 38192.0 KB |
| `strings` | 2120.3 KB | 2120.3 KB | 6965.2 KB | 7804.4 KB | 8592.0 KB | 10256.0 KB | 26880.0 KB | 3232.0 KB |
| `classes` | 144.8 KB | 144.8 KB | 392.3 KB | 424.4 KB | 2112.0 KB | 1536.0 KB | 22720.0 KB | 1504.0 KB |
| `sort` | 148.8 KB | 148.8 KB | 22038.2 KB | 29754.3 KB | 23792.0 KB | 4176.0 KB | 32976.0 KB | 4352.0 KB |

## Compile Time

| Workload | `tork-aot` | `tork-aot-ftlc` | `tork` | `luau-native` | `luajit` | `swift` | `python` | `blood` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `fib` | 109.916 ms | 169.501 ms | 2.86 us | 6.97 us | 2.06 us | 1465.451 ms | 26.58 us | 1170.734 ms |
| `loops` | 129.501 ms | 215.439 ms | 3.33 us | 8.58 us | 3.44 us | 988.429 ms | 36.40 us | 691.216 ms |
| `mandelbrot` | 161.684 ms | 217.789 ms | 5.65 us | 18.86 us | 6.31 us | 517.420 ms | 60.21 us | 747.532 ms |
| `matmul` | 146.562 ms | 172.759 ms | 9.08 us | 29.10 us | 9.42 us | 586.817 ms | 92.31 us | 526.315 ms |
| `nbody` | 268.210 ms | 177.332 ms | 22.32 us | 60.76 us | 35.86 us | 583.902 ms | 301.34 us | 441.174 ms |
| `nbody_struct` | 330.281 ms | 189.292 ms | 32.74 us | 69.90 us | 36.19 us | 605.208 ms | 298.64 us | 516.071 ms |
| `particles` | 214.437 ms | 178.355 ms | 15.14 us | 34.22 us | 11.56 us | 565.527 ms | 136.79 us | 533.063 ms |
| `spectralnorm` | 223.190 ms | 181.228 ms | 13.52 us | 31.39 us | 10.81 us | 584.053 ms | 136.82 us | 430.001 ms |
| `fannkuch` | 173.450 ms | 169.917 ms | 9.54 us | 27.97 us | 9.94 us | 482.665 ms | 132.23 us | 449.289 ms |
| `binarytrees` | 186.339 ms | 209.348 ms | 6.66 us | 19.97 us | 6.59 us | 762.923 ms | 82.26 us | 822.907 ms |
| `array` | 154.779 ms | 185.916 ms | 3.77 us | 9.64 us | 3.87 us | 493.514 ms | 46.70 us | 517.828 ms |
| `map` | 177.704 ms | 188.554 ms | 6.47 us | 15.04 us | 5.62 us | 658.145 ms | 90.60 us | 647.647 ms |
| `strings` | 237.006 ms | 202.787 ms | 7.00 us | 16.37 us | 5.75 us | 669.495 ms | 76.44 us | 656.804 ms |
| `classes` | 220.844 ms | 196.612 ms | 13.60 us | 31.24 us | 15.10 us | 492.112 ms | 186.76 us | 507.260 ms |
| `sort` | 218.710 ms | 200.644 ms | 6.67 us | 16.58 us | 6.00 us | 972.313 ms | 89.83 us | 617.562 ms |

## Checksum Verification

Every runtime produced identical checksums across all 15 workloads:

| Workload | Checksum |
| --- | --- |
| `fib` | `3524578` |
| `loops` | `100000007` |
| `mandelbrot` | `397380` |
| `matmul` | `9802.000000` |
| `nbody` | `-0.169237033` |
| `nbody_struct` | `-0.169237033` |
| `particles` | `434016.6273` |
| `spectralnorm` | `1.274224131` |
| `fannkuch` | `862930` |
| `binarytrees` | `6444382` |
| `array` | `5000000` |
| `map` | `200001000000` |
| `strings` | `15591416` |
| `classes` | `20499996` |
| `sort` | `1009425` |
