func benchRun() -> String {
    var sum: Int64 = 0
    for _ in 0..<10 {
        var t: [Int64] = []
        for i in 1...1_000_000 {
            t.append(Int64(i))
        }
        for i in 0..<t.count {
            sum += t[i]
        }
        for v in t {
            sum -= v
        }
        for v in t {
            sum += v % 2
        }
    }
    return String(sum)
}
