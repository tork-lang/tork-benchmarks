import Foundation

@inline(__always)
func entry(_ i: Int, _ j: Int) -> Double {
    let ij = Double(i + j - 1)
    return 1.0 / (ij * (ij - 1.0) * 0.5 + Double(i))
}

func av(_ x: [Double], _ y: inout [Double], _ n: Int) {
    for i in 1...n {
        var a = 0.0
        for j in 1...n {
            a += x[j - 1] * entry(i, j)
        }
        y[i - 1] = a
    }
}

func atv(_ x: [Double], _ y: inout [Double], _ n: Int) {
    for i in 1...n {
        var a = 0.0
        for j in 1...n {
            a += x[j - 1] * entry(j, i)
        }
        y[i - 1] = a
    }
}

func benchRun() -> String {
    let n = 600
    var u = [Double](repeating: 1.0, count: n)
    var v = [Double](repeating: 0.0, count: n)
    var t = [Double](repeating: 0.0, count: n)
    for _ in 0..<10 {
        av(u, &t, n); atv(t, &v, n)
        av(v, &t, n); atv(t, &u, n)
    }
    var vBv = 0.0, vv = 0.0
    for i in 0..<n {
        vBv += u[i] * v[i]
        vv += v[i] * v[i]
    }
    return String(format: "%.9f", (vBv / vv).squareRoot())
}
