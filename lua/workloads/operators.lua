-- A value type with arithmetic and comparison metamethods.
local V = {}
V.__index = V

local function new(x, y)
    return setmetatable({ x = x, y = y }, V)
end

V.__add = function(a, b)
    return new(a.x + b.x, a.y + b.y)
end
V.__sub = function(a, b)
    return new(a.x - b.x, a.y - b.y)
end
V.__mul = function(a, k)
    return new(a.x * k, a.y * k)
end
V.__unm = function(a)
    return new(-a.x, -a.y)
end
V.__eq = function(a, b)
    return a.x == b.x and a.y == b.y
end
V.__lt = function(a, b)
    return a.x < b.x
end

local acc = new(0, 0)
local step = new(0.5, -0.25)
local same = 0
for i = 1, 1000000 do
    local p = new(i % 10, i % 3)
    acc = acc + (p - step) * 0.5 + -step
    if p == new(i % 10, i % 3) then
        same = same + 1
    end
    if acc < p then
        same = same + 1
    end
end
return acc.x + acc.y + same
