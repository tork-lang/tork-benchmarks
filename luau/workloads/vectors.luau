-- Vector math: arithmetic, components and the vector library.
local pos, vel = {}, {}
for i = 1, 1000 do
    pos[i] = vector.create(i, i * 0.5, -i)
    vel[i] = vector.create(1, 0.25 * (i % 4), 0.5)
end
local total = 0
for step = 1, 300 do
    local center = vector.zero
    for i = 1, 1000 do
        local p = pos[i] + vel[i] * 0.01
        pos[i] = p
        center = center + p
        total = total + vector.magnitude(p) * 0.001 + p.x * 0.0001
    end
    center = center / 1000
    for i = 1, 1000, 10 do
        local d = vector.normalize(pos[i] - center)
        total = total + vector.dot(d, vel[i]) + vector.cross(d, vel[i]).y
    end
end
return math.floor(total)
