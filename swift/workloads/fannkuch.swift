func fannkuch(_ n: Int) -> (Int, Int) {
    var perm = [Int](repeating: 0, count: n)
    var perm1 = [Int](repeating: 0, count: n)
    var count = [Int](repeating: 0, count: n)
    for i in 0..<n { perm1[i] = i }
    var maxFlips = 0, checksum = 0, sign = 1
    var r = n
    while true {
        while r != 1 {
            count[r - 1] = r
            r -= 1
        }
        for i in 0..<n { perm[i] = perm1[i] }
        var flips = 0
        var k = perm[0]
        while k != 0 {
            var i = 0, j = k
            while i < j {
                perm.swapAt(i, j)
                i += 1; j -= 1
            }
            flips += 1
            k = perm[0]
        }
        if flips > maxFlips { maxFlips = flips }
        checksum += sign * flips
        sign = -sign
        while true {
            if r == n { return (checksum, maxFlips) }
            let first = perm1[0]
            for i in 0..<r { perm1[i] = perm1[i + 1] }
            perm1[r] = first
            count[r] -= 1
            if count[r] > 0 { break }
            r += 1
        }
    }
}

func benchRun() -> String {
    let (c, f) = fannkuch(9)
    return String(c * 100 + f)
}
