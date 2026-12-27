--!native
-- Game-loop particle simulation: 10,000 entities x 500 frames (5M updates).
type Particle = { x: number, y: number, vx: number, vy: number }

local function stepAll(ps: { Particle }, n: number, frames: number): number
    local dt = 1.0 / 60.0
    local grav = 9.81 * dt
    for _ = 1, frames do
        for i = 1, n do
            local p = ps[i]
            local vx = p.vx * 0.999
            local vy = (p.vy - grav) * 0.999
            local x = p.x + vx * dt
            local y = p.y + vy * dt
            if y < 0.0 then
                y = -y
                vy = -vy * 0.8
            end
            if x < 0.0 then
                x = -x
                vx = -vx * 0.8
            elseif x > 100.0 then
                x = 200.0 - x
                vx = -vx * 0.8
            end
            p.x = x
            p.y = y
            p.vx = vx
            p.vy = vy
        end
    end
    local sum = 0.0
    for i = 1, n do
        local p = ps[i]
        sum += p.x + p.y
    end
    return sum
end

local ps: { Particle } = table.create(10000)
for i = 0, 9999 do
    ps[i + 1] = {
        x = (i % 100) * 0.5,
        y = math.floor(i / 100) * 0.5,
        vx = ((i % 17) - 8) * 1.25,
        vy = ((i % 13) - 6) * 1.25,
    }
end
return string.format("%.4f", stepAll(ps, #ps, 500))
