-- Method calls through a metatable.
local Counter = {}
Counter.__index = Counter

function Counter.new(step)
    return setmetatable({ value = 0, step = step }, Counter)
end

function Counter:add(n)
    self.value = self.value + n * self.step
end

function Counter:get()
    return self.value
end

local a = Counter.new(1)
local b = Counter.new(2)
for i = 1, 5000000 do
    a:add(i % 3)
    b:add(a:get() % 5)
end
return a:get() + b:get()
