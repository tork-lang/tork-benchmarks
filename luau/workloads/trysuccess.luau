-- A protected call that succeeds.
local function work(x)
    return x * 2
end

local sum = 0
for i = 1, 5000000 do
    local ok, v = pcall(work, i)
    if ok then
        sum = sum + v
    end
end
return sum
