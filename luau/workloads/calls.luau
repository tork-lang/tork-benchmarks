-- Function calls with arguments and multiple results.
local function add3(a, b, c)
    return a + b + c
end

local function pair(x)
    return x, x + 1
end

local sum = 0
for i = 1, 10000000 do
    local a, b = pair(i)
    sum = sum + add3(a, b, 1)
end
return sum
