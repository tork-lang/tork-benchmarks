import Foundation

func benchRun() -> String {
    var sum: Int64 = 0
    for i in 1...20_000_000 {
        sum += Int64(i % 7) * 2 - 1
    }
    var x = 0.5
    for _ in 1...10_000_000 {
        x = x * 1.0000001 + 0.25
        x = x - 0.25
    }
    return String(sum + Int64(floor(x)))
}
