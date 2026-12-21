-- Closure creation, upvalue reads and writes, and calls.
local function make(n)
    local count = 0
    return function(x)
        count = count + x
        return count + n
    end
end

local sum = 0
for i = 1, 2000000 do
    local f = make(i)
    sum = sum + f(1) + f(2)
end
return sum
