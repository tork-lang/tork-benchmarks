--!native
-- workloads/spectralnorm.luau with type annotations, for native code.
-- Numeric arrays and function calls in inner loops.
local function A(i: number, j: number): number
    local ij = i + j - 1
    return 1.0 / (ij * (ij - 1) * 0.5 + i)
end

local function Av(x: { number }, y: { number }, n: number)
    for i = 1, n do
        local a = 0
        for j = 1, n do
            a = a + x[j] * A(i, j)
        end
        y[i] = a
    end
end

local function Atv(x: { number }, y: { number }, n: number)
    for i = 1, n do
        local a = 0
        for j = 1, n do
            a = a + x[j] * A(j, i)
        end
        y[i] = a
    end
end

local function AtAv(x: { number }, y: { number }, t: { number }, n: number)
    Av(x, t, n)
    Atv(t, y, n)
end

local n = 600
local u, v, t = table.create(n, 1), table.create(n, 0), table.create(n, 0)
for _ = 1, 10 do
    AtAv(u, v, t, n)
    AtAv(v, u, t, n)
end
local vBv, vv = 0, 0
for i = 1, n do
    local ui, vi = u[i], v[i]
    vBv = vBv + ui * vi
    vv = vv + vi * vi
end
return string.format("%.9f", math.sqrt(vBv / vv))
