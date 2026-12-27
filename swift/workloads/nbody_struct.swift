import Foundation

struct Body {
    var x: Double, y: Double, z: Double
    var vx: Double, vy: Double, vz: Double
    var mass: Double
}

func benchRun() -> String {
    let pi = Double.pi
    let solarMass = 4.0 * pi * pi
    let days = 365.24
    var bodies: [Body] = [
        Body(x: 0, y: 0, z: 0, vx: 0, vy: 0, vz: 0, mass: solarMass),
        Body(x: 4.84143144246472090e+00, y: -1.16032004402742839e+00, z: -1.03622044471123109e-01,
             vx: 1.66007664274403694e-03 * days, vy: 7.69901118419740425e-03 * days,
             vz: -6.90460016972063023e-05 * days, mass: 9.54791938424326609e-04 * solarMass),
        Body(x: 8.34336671824457987e+00, y: 4.12479856412430479e+00, z: -4.03523417114321381e-01,
             vx: -2.76742510726862411e-03 * days, vy: 4.99852801234917238e-03 * days,
             vz: 2.30417297573763929e-05 * days, mass: 2.85885980666130812e-04 * solarMass),
        Body(x: 1.28943695621391310e+01, y: -1.51111514016986312e+01, z: -2.23307578892655734e-01,
             vx: 2.96460137564761618e-03 * days, vy: 2.37847173959480950e-03 * days,
             vz: -2.96589568540237556e-05 * days, mass: 4.36624404335156298e-05 * solarMass),
        Body(x: 1.53796971148509165e+01, y: -2.59193146099879641e+01, z: 1.79258772950371181e-01,
             vx: 2.68067772490389322e-03 * days, vy: 1.62824170038242295e-03 * days,
             vz: -9.51592254519715870e-05 * days, mass: 5.15138902046611451e-05 * solarMass),
    ]
    let n = bodies.count
    let dt = 0.01
    for _ in 0..<500_000 {
        for i in 0..<n {
            let bix = bodies[i].x, biy = bodies[i].y, biz = bodies[i].z, bimass = bodies[i].mass
            var bivx = bodies[i].vx, bivy = bodies[i].vy, bivz = bodies[i].vz
            for j in (i + 1)..<n {
                let dx = bix - bodies[j].x, dy = biy - bodies[j].y, dz = biz - bodies[j].z
                let d2 = dx * dx + dy * dy + dz * dz
                let mag = dt / (d2 * d2.squareRoot())
                let bm1 = bodies[j].mass * mag
                bivx -= dx * bm1; bivy -= dy * bm1; bivz -= dz * bm1
                let bm2 = bimass * mag
                bodies[j].vx += dx * bm2; bodies[j].vy += dy * bm2; bodies[j].vz += dz * bm2
            }
            bodies[i].vx = bivx; bodies[i].vy = bivy; bodies[i].vz = bivz
            bodies[i].x = bix + dt * bivx; bodies[i].y = biy + dt * bivy; bodies[i].z = biz + dt * bivz
        }
    }
    var e = 0.0
    for i in 0..<n {
        let bi = bodies[i]
        e += 0.5 * bi.mass * (bi.vx * bi.vx + bi.vy * bi.vy + bi.vz * bi.vz)
        for j in (i + 1)..<n {
            let bj = bodies[j]
            let dx = bi.x - bj.x, dy = bi.y - bj.y, dz = bi.z - bj.z
            e -= bi.mass * bj.mass / (dx * dx + dy * dy + dz * dz).squareRoot()
        }
    }
    return String(format: "%.9f", e)
}
