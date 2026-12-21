-- A protected call that fails.
local function fail(x)
    error(x, 0)
end

local sum = 0
for i = 1, 1000000 do
    local ok, e = pcall(fail, i)
    if not ok then
        sum = sum + e
    end
end
return sum
