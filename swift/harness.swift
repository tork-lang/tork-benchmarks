#if canImport(Darwin)
import Darwin
#elseif canImport(Glibc)
import Glibc
#endif

@inline(never)
func benchNowNs() -> Int64 {
    var ts = timespec()
    #if canImport(Darwin)
    clock_gettime(CLOCK_UPTIME_RAW, &ts)
    #else
    clock_gettime(CLOCK_MONOTONIC, &ts)
    #endif
    return Int64(ts.tv_sec) * 1_000_000_000 + Int64(ts.tv_nsec)
}

func benchPeakRss() -> UInt64 {
    var ru = rusage()
    if getrusage(RUSAGE_SELF, &ru) != 0 { return 0 }
    #if canImport(Darwin)
    return UInt64(ru.ru_maxrss)
    #else
    return UInt64(ru.ru_maxrss) * 1024
    #endif
}

func benchEscapeJson(_ s: String) -> String {
    var out = ""
    out.reserveCapacity(s.count)
    for ch in s {
        switch ch {
        case "\"": out += "\\\""
        case "\\": out += "\\\\"
        default: out.append(ch)
        }
    }
    return out
}

@main
struct BenchMain {
    static func main() {
        let mode = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "time"
        if mode == "time" {
            let t0 = benchNowNs()
            let res = benchRun()
            let t1 = benchNowNs()
            print("{\"run_ns\":\(t1 - t0),\"result\":\"\(benchEscapeJson(res))\"}")
        } else if mode == "mem" {
            let res = benchRun()
            let rss = benchPeakRss()
            print("{\"heap_peak\":\(rss),\"alloc_total\":null,\"heap_live\":null,\"result\":\"\(benchEscapeJson(res))\"}")
        } else if mode == "gc" {
            let res = benchRun()
            print("{\"gc_pause_max_ns\":null,\"gc_total_ns\":null,\"result\":\"\(benchEscapeJson(res))\"}")
        } else {
            fputs("unknown mode \(mode)\n", stderr)
            exit(2)
        }
    }
}
