-- Object construction and method calls on a small class hierarchy, in the
-- metatable idiom.
local Vec = {}
Vec.__index = Vec

function Vec.new(x, y)
    return setmetatable({ x = x, y = y }, Vec)
end

function Vec:add(o)
    return Vec.new(self.x + o.x, self.y + o.y)
end

function Vec:dot(o)
    return self.x * o.x + self.y * o.y
end

local Shape = {}
Shape.__index = Shape

function Shape.new(x, y)
    return setmetatable({ pos = Vec.new(x, y), hits = 0 }, Shape)
end

function Shape:hit(n)
    self.hits = self.hits + n
end

function Shape:area()
    return 0
end

local Circle = setmetatable({}, { __index = Shape })
Circle.__index = Circle

function Circle.new(x, y, r)
    local self = setmetatable(Shape.new(x, y), Circle)
    self.r = r
    return self
end

function Circle:area()
    return 3 * self.r * self.r
end

local total = 0
local origin = Vec.new(1, 2)
for i = 1, 1000000 do
    local c = Circle.new(i % 7, i % 5, i % 3)
    c:hit(2)
    c:hit(i % 4)
    local p = c.pos:add(origin)
    total = total + c:area() + c.hits + p:dot(origin)
end
return total
