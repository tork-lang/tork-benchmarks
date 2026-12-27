import Foundation

func benchRun() -> String {
    var total = 0
    for round in 1...40 {
        var parts: [String] = []
        parts.reserveCapacity(20_000)
        for i in 1...20_000 {
            parts.append("item\(i):\(i * round)")
        }
        let s = parts.joined(separator: ",")
        total += s.utf8.count
        var f: [String] = []
        f.reserveCapacity(5_000)
        for i in 1...5_000 {
            f.append(String(format: "%d-%@-%.2f", i, "x", Double(i) / 3.0))
        }
        total += f.joined().utf8.count
        var acc = ""
        for i in 1...2_000 {
            acc.append(Character(UnicodeScalar(65 + (i % 26))!))
        }
        total += acc.utf8.count + acc.uppercased().utf8.count
    }
    return String(total)
}
