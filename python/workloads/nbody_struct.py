import math


class Body:
    __slots__ = ("x", "y", "z", "vx", "vy", "vz", "mass")

    def __init__(self, x, y, z, vx, vy, vz, mass):
        self.x = x
        self.y = y
        self.z = z
        self.vx = vx
        self.vy = vy
        self.vz = vz
        self.mass = mass


def run():
    pi = math.pi
    solar_mass = 4.0 * pi * pi
    days = 365.24
    bodies = [
        Body(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, solar_mass),
        Body(4.84143144246472090e+00, -1.16032004402742839e+00, -1.03622044471123109e-01,
             1.66007664274403694e-03 * days, 7.69901118419740425e-03 * days,
             -6.90460016972063023e-05 * days, 9.54791938424326609e-04 * solar_mass),
        Body(8.34336671824457987e+00, 4.12479856412430479e+00, -4.03523417114321381e-01,
             -2.76742510726862411e-03 * days, 4.99852801234917238e-03 * days,
             2.30417297573763929e-05 * days, 2.85885980666130812e-04 * solar_mass),
        Body(1.28943695621391310e+01, -1.51111514016986312e+01, -2.23307578892655734e-01,
             2.96460137564761618e-03 * days, 2.37847173959480950e-03 * days,
             -2.96589568540237556e-05 * days, 4.36624404335156298e-05 * solar_mass),
        Body(1.53796971148509165e+01, -2.59193146099879641e+01, 1.79258772950371181e-01,
             2.68067772490389322e-03 * days, 1.62824170038242295e-03 * days,
             -9.51592254519715870e-05 * days, 5.15138902046611451e-05 * solar_mass),
    ]
    sqrt = math.sqrt
    n = len(bodies)
    dt = 0.01
    for _ in range(500000):
        for i in range(n):
            bi = bodies[i]
            bix, biy, biz, bimass = bi.x, bi.y, bi.z, bi.mass
            bivx, bivy, bivz = bi.vx, bi.vy, bi.vz
            for j in range(i + 1, n):
                bj = bodies[j]
                dx = bix - bj.x
                dy = biy - bj.y
                dz = biz - bj.z
                d2 = dx * dx + dy * dy + dz * dz
                mag = dt / (d2 * sqrt(d2))
                bm1 = bj.mass * mag
                bivx -= dx * bm1
                bivy -= dy * bm1
                bivz -= dz * bm1
                bm2 = bimass * mag
                bj.vx += dx * bm2
                bj.vy += dy * bm2
                bj.vz += dz * bm2
            bi.vx, bi.vy, bi.vz = bivx, bivy, bivz
            bi.x = bix + dt * bivx
            bi.y = biy + dt * bivy
            bi.z = biz + dt * bivz
    e = 0.0
    for i in range(n):
        bi = bodies[i]
        e += 0.5 * bi.mass * (bi.vx * bi.vx + bi.vy * bi.vy + bi.vz * bi.vz)
        for j in range(i + 1, n):
            bj = bodies[j]
            dx = bi.x - bj.x
            dy = bi.y - bj.y
            dz = bi.z - bj.z
            e -= bi.mass * bj.mass / sqrt(dx * dx + dy * dy + dz * dz)
    return "%.9f" % e
