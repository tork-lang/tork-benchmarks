import Foundation

struct Particle {
    var x: Double
    var y: Double
    var vx: Double
    var vy: Double
}

func benchRun() -> String {
    var ps: [Particle] = []
    ps.reserveCapacity(10_000)
    for i in 0..<10_000 {
        ps.append(Particle(
            x: Double(i % 100) * 0.5,
            y: Double(i / 100) * 0.5,
            vx: Double((i % 17) - 8) * 1.25,
            vy: Double((i % 13) - 6) * 1.25
        ))
    }
    let dt = 1.0 / 60.0
    let grav = 9.81 * dt
    let n = ps.count
    for _ in 0..<500 {
        for i in 0..<n {
            var vx = ps[i].vx * 0.999
            var vy = (ps[i].vy - grav) * 0.999
            var x = ps[i].x + vx * dt
            var y = ps[i].y + vy * dt
            if y < 0.0 {
                y = -y
                vy = -vy * 0.8
            }
            if x < 0.0 {
                x = -x
                vx = -vx * 0.8
            } else if x > 100.0 {
                x = 200.0 - x
                vx = -vx * 0.8
            }
            ps[i].x = x
            ps[i].y = y
            ps[i].vx = vx
            ps[i].vy = vy
        }
    }
    var sum = 0.0
    for i in 0..<n {
        sum += ps[i].x + ps[i].y
    }
    return String(format: "%.4f", sum)
}
