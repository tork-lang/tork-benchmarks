-- 3D math: vector functions, a quaternion rotation, matrix products and
-- transforms, and ray tests, with vectors as {x, y, z} tables (Lua has no
-- vector type), and quaternions and 4x4 column-major matrices as tables.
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
local function vscale(a, k)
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
local function vdiv(a, k)
    return { x = a.x / k, y = a.y / k, z = a.z / k }
end
local function lerp(a, b, t)
    return { x = a.x + (b.x - a.x) * t, y = a.y + (b.y - a.y) * t, z = a.z + (b.z - a.z) * t }
end
local function quat(axis, angle)
    local s = math.sin(angle / 2)
    return { v = vscale(normalize(axis), s), w = math.cos(angle / 2) }
end

local function rotate(q, v)
    local t = vscale(cross(q.v, v), 2)
    return add(add(v, vscale(t, q.w)), cross(q.v, t))
end

local function identity()
    return { 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1 }
end

local function translation(v)
    local m = identity()
    m[13], m[14], m[15] = v.x, v.y, v.z
    return m
end

local function scale(s)
    local m = identity()
    m[1], m[6], m[11] = s, s, s
    return m
end

local function rotation(q)
    local x, y, z, w = q.v.x, q.v.y, q.v.z, q.w
    local m = identity()
    m[1] = 1 - 2 * (y * y + z * z)
    m[5] = 2 * (x * y - z * w)
    m[9] = 2 * (x * z + y * w)
    m[2] = 2 * (x * y + z * w)
    m[6] = 1 - 2 * (x * x + z * z)
    m[10] = 2 * (y * z - x * w)
    m[3] = 2 * (x * z - y * w)
    m[7] = 2 * (y * z + x * w)
    m[11] = 1 - 2 * (x * x + y * y)
    return m
end

local function mul(a, b)
    local r = {}
    for j = 0, 3 do
        local b1, b2, b3, b4 = b[j * 4 + 1], b[j * 4 + 2], b[j * 4 + 3], b[j * 4 + 4]
        for i = 1, 4 do
            r[j * 4 + i] = a[i] * b1 + a[4 + i] * b2 + a[8 + i] * b3 + a[12 + i] * b4
        end
    end
    return r
end

local function transform(m, p)
    local x, y, z = p.x, p.y, p.z
    local w = m[4] * x + m[8] * y + m[12] * z + m[16]
    local r = vec(m[1] * x + m[5] * y + m[9] * z + m[13], m[2] * x + m[6] * y + m[10] * z + m[14],
        m[3] * x + m[7] * y + m[11] * z + m[15])
    if w ~= 0 and w ~= 1 then
        r = vdiv(r, w)
    end
    return r
end

local function raySphere(o, d, c, radius)
    local oc = sub(o, c)
    local a = dot(d, d)
    local b = dot(oc, d)
    local k = dot(oc, oc) - radius * radius
    local disc = b * b - a * k
    if a == 0 or disc < 0 then
        return nil
    end
    local s = math.sqrt(disc)
    local t = (-b - s) / a
    if t < 0 then
        t = (-b + s) / a
    end
    if t >= 0 then
        return t
    end
    return nil
end

local pts = {}
for i = 1, 2000 do
    pts[i] = vec(i % 17 - 8, i % 13 - 6, i % 7 - 3)
end
local axis = normalize(vec(1, 2, 3))
local dir = vec(0, 0, 1)
local center = vec(0, 0, 4)
local total = 0
for step = 1, 60 do
    local q = quat(axis, step * 0.01)
    local m = mul(mul(translation(vec(step, 0, -step)), rotation(q)), scale(1.5))
    for i = 1, 2000 do
        local p = pts[i]
        local r = rotate(q, p)
        local w = transform(m, r)
        local n = normalize(w)
        total = total + (magnitude(w) * 0.001 + dot(n, dir) + cross(n, dir).y + lerp(r, w, 0.25).x * 0.01)
        local t = raySphere(p, dir, center, 2)
        if t then
            total = total + t
        end
    end
end
return math.floor(total)
