--!native
-- workloads/classes.luau with type annotations, for native code.
-- Object construction and method calls on a small class hierarchy, in the
-- metatable idiom.
type Vec = { x: number, y: number }
type Shape = { pos: Vec, hits: number }
type Circle = { pos: Vec, hits: number, r: number }

local Vec = {}
Vec.__index = Vec

function Vec.new(x: number, y: number)
    return setmetatable({ x = x, y = y }, Vec)
end

function Vec:add(o: Vec)
    return Vec.new(self.x + o.x, self.y + o.y)
end

function Vec:dot(o: Vec): number
    return self.x * o.x + self.y * o.y
end

local Shape = {}
Shape.__index = Shape

function Shape.new(x: number, y: number)
    return setmetatable({ pos = Vec.new(x, y), hits = 0 }, Shape)
end

function Shape:hit(n: number)
    self.hits = self.hits + n
end

function Shape:area(): number
    return 0
end

local Circle = setmetatable({}, { __index = Shape })
Circle.__index = Circle

function Circle.new(x: number, y: number, r: number)
    local self = setmetatable(Shape.new(x, y), Circle)
    self.r = r
    return self
end

function Circle:area(): number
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
