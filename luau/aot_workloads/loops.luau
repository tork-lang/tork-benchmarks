--!native
-- workloads/loops.luau with type annotations, for native code.
-- Numeric loops and arithmetic.
local sum = 0
for i = 1, 20000000 do
    sum = sum + i % 7 * 2 - 1
end
local x = 0.5
for _ = 1, 10000000 do
    x = x * 1.0000001 + 0.25
    x = x - 0.25
end
return sum + math.floor(x)
