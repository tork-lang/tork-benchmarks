import Foundation

func benchRun() -> String {
    let n = 200
    let total = n * n
    var a = [Double](repeating: 0.0, count: total)
    var b = [Double](repeating: 0.0, count: total)
    var c = [Double](repeating: 0.0, count: total)
    for i in 0..<n {
        let row = i * n
        for j in 0..<n {
            let idx = row + j
            a[idx] = Double((i * 3 + j * 7) % 100) * 0.01
            b[idx] = Double((i * 5 + j * 11) % 100) * 0.01
        }
    }
    for i in 0..<n {
        let irow = i * n
        for k in 0..<n {
            let aik = a[irow + k]
            let krow = k * n
            for j in 0..<n {
                c[irow + j] += aik * b[krow + j]
            }
        }
    }
    var diag = 0.0
    for i in 0..<n {
        diag += c[i * n + i]
    }
    return String(format: "%.6f", diag)
}
