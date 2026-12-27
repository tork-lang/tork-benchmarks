func benchRun() -> String {
    let n = 200_000
    var keys: [String] = []
    keys.reserveCapacity(n)
    for i in 1...n {
        keys.append("key\(i)")
    }
    var sum: Int64 = 0
    for _ in 0..<5 {
        var m: [String: Int64] = [:]
        m.reserveCapacity(n)
        for i in 1...n {
            m[keys[i - 1]] = Int64(i)
        }
        for i in 1...n {
            sum += m[keys[i - 1]] ?? 0
        }
        var h: [Double: Int64] = [:]
        h.reserveCapacity(n)
        for i in 1...n {
            h[Double(i) * 7.5] = Int64(i)
        }
        for i in 1...n {
            sum += h[Double(i) * 7.5] ?? 0
        }
        var toRemove: [String] = []
        for (k, v) in m where v % 1000 == 0 {
            toRemove.append(k)
        }
        for k in toRemove {
            m.removeValue(forKey: k)
        }
    }
    return String(sum)
}
