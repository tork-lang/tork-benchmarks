struct SortRec {
    let key: Int
    let id: Int
}

func benchRun() -> String {
    var total: Int64 = 0
    for round in 1...10 {
        var nums: [Int] = []
        var strs: [String] = []
        var recs: [SortRec] = []
        nums.reserveCapacity(50_000)
        strs.reserveCapacity(50_000)
        recs.reserveCapacity(50_000)
        var x: Double = Double(round)
        for i in 1...50_000 {
            x = (x * 1_103_515_245.0 + 12_345.0).truncatingRemainder(dividingBy: 2_147_483_648.0)
            let xi = Int(x)
            nums.append(xi % 100_000)
            strs.append("s\(xi % 9973)")
            recs.append(SortRec(key: xi % 1000, id: i))
        }
        nums.sort()
        strs.sort()
        recs.sort { $0.key < $1.key }
        total += Int64(nums[0] + nums[49_999] + strs[24_999].utf8.count + recs[0].key + recs[49_999].key)
    }
    return String(total)
}
