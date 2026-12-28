--!native
-- workloads/array.luau with type annotations, for native code.
-- Array build and iteration.
local sum = 0
for _ = 1, 10 do
    local t: { number } = {}
    for i = 1, 1000000 do
        t[#t + 1] = i
    end
    for i = 1, #t do
        sum = sum + t[i]
    end
    for _, v in ipairs(t) do
        sum = sum - v
    end
    for _, v in t do
        sum = sum + v % 2
    end
end
return sum
