--!native
-- N-body orbital simulation (500,000 steps) using typed Luau native tables.
type Body = {
    x: number, y: number, z: number,
    vx: number, vy: number, vz: number,
    mass: number,
}

local pi = math.pi
local solarMass = 4.0 * pi * pi
local days = 365.24

local bodies: { Body } = {
    { x = 0.0, y = 0.0, z = 0.0, vx = 0.0, vy = 0.0, vz = 0.0, mass = solarMass },
    {
        x = 4.84143144246472090e+00, y = -1.16032004402742839e+00, z = -1.03622044471123109e-01,
        vx = 1.66007664274403694e-03 * days, vy = 7.69901118419740425e-03 * days,
        vz = -6.90460016972063023e-05 * days, mass = 9.54791938424326609e-04 * solarMass,
    },
    {
        x = 8.34336671824457987e+00, y = 4.12479856412430479e+00, z = -4.03523417114321381e-01,
        vx = -2.76742510726862411e-03 * days, vy = 4.99852801234917238e-03 * days,
        vz = 2.30417297573763929e-05 * days, mass = 2.85885980666130812e-04 * solarMass,
    },
    {
        x = 1.28943695621391310e+01, y = -1.51111514016986312e+01, z = -2.23307578892655734e-01,
        vx = 2.96460137564761618e-03 * days, vy = 2.37847173959480950e-03 * days,
        vz = -2.96589568540237556e-05 * days, mass = 4.36624404335156298e-05 * solarMass,
    },
    {
        x = 1.53796971148509165e+01, y = -2.59193146099879641e+01, z = 1.79258772950371181e-01,
        vx = 2.68067772490389322e-03 * days, vy = 1.62824170038242295e-03 * days,
        vz = -9.51592254519715870e-05 * days, mass = 5.15138902046611451e-05 * solarMass,
    },
}

local sqrt = math.sqrt

local function advance(bs: { Body }, nbody: number, dt: number)
    for i = 1, nbody do
        local bi = bs[i]
        local bix, biy, biz, bimass = bi.x, bi.y, bi.z, bi.mass
        local bivx, bivy, bivz = bi.vx, bi.vy, bi.vz
        for j = i + 1, nbody do
            local bj = bs[j]
            local dx = bix - bj.x
            local dy = biy - bj.y
            local dz = biz - bj.z
            local d2 = dx * dx + dy * dy + dz * dz
            local mag = dt / (d2 * sqrt(d2))
            local bm1 = bj.mass * mag
            bivx -= dx * bm1
            bivy -= dy * bm1
            bivz -= dz * bm1
            local bm2 = bimass * mag
            bj.vx += dx * bm2
            bj.vy += dy * bm2
            bj.vz += dz * bm2
        end
        bi.vx, bi.vy, bi.vz = bivx, bivy, bivz
        bi.x = bix + dt * bivx
        bi.y = biy + dt * bivy
        bi.z = biz + dt * bivz
    end
end

local function energy(bs: { Body }, nbody: number): number
    local e = 0.0
    for i = 1, nbody do
        local bi = bs[i]
        e += 0.5 * bi.mass * (bi.vx * bi.vx + bi.vy * bi.vy + bi.vz * bi.vz)
        for j = i + 1, nbody do
            local bj = bs[j]
            local dx = bi.x - bj.x
            local dy = bi.y - bj.y
            local dz = bi.z - bj.z
            e -= bi.mass * bj.mass / sqrt(dx * dx + dy * dy + dz * dz)
        end
    end
    return e
end

local n = #bodies
for _ = 1, 500000 do
    advance(bodies, n, 0.01)
end
return string.format("%.9f", energy(bodies, n))
