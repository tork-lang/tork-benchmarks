func mandelbrot(_ size: Int) -> Int {
    var inside = 0
    let inv = 2.0 / Double(size)
    for y in 0..<size {
        let ci = Double(y) * inv - 1.0
        for x in 0..<size {
            let cr = Double(x) * inv - 1.5
            var zr = 0.0
            var zi = 0.0
            var escaped = false
            for _ in 1...50 {
                let zr2 = zr * zr
                let zi2 = zi * zi
                if zr2 + zi2 > 4.0 {
                    escaped = true
                    break
                }
                zi = 2.0 * zr * zi + ci
                zr = zr2 - zi2 + cr
            }
            if !escaped { inside += 1 }
        }
    }
    return inside
}

func benchRun() -> String {
    return String(mandelbrot(1000))
}
