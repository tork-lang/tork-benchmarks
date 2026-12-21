-- Vector math: arithmetic, components and normalization, with vectors as
-- {x, y, z} tables and local functions (Lua has no vector type).
local sqrt = math.sqrt
local function vec(x, y, z)
    return { x = x, y = y, z = z }
end
local function add(a, b)
    return { x = a.x + b.x, y = a.y + b.y, z = a.z + b.z }
end
local function sub(a, b)
    return { x = a.x - b.x, y = a.y - b.y, z = a.z - b.z }
end
local function scale(a, k)
    return { x = a.x * k, y = a.y * k, z = a.z * k }
end
local function dot(a, b)
    return a.x * b.x + a.y * b.y + a.z * b.z
end
local function cross(a, b)
    return { x = a.y * b.z - a.z * b.y, y = a.z * b.x - a.x * b.z, z = a.x * b.y - a.y * b.x }
end
local function magnitude(a)
    return sqrt(a.x * a.x + a.y * a.y + a.z * a.z)
end
local function normalize(a)
    local m = magnitude(a)
    return { x = a.x / m, y = a.y / m, z = a.z / m }
end
local pos, vel = {}, {}
for i = 1, 1000 do
    pos[i] = vec(i, i * 0.5, -i)
    vel[i] = vec(1, 0.25 * (i % 4), 0.5)
end
local total = 0
for step = 1, 300 do
    local center = vec(0, 0, 0)
    for i = 1, 1000 do
        local p = add(pos[i], scale(vel[i], 0.01))
        pos[i] = p
        center = add(center, p)
        total = total + magnitude(p) * 0.001 + p.x * 0.0001
    end
    center = scale(center, 1 / 1000)
    for i = 1, 1000, 10 do
        local d = normalize(sub(pos[i], center))
        total = total + dot(d, vel[i]) + cross(d, vel[i]).y
    end
end
return math.floor(total)
