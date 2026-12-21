-- Builtin-heavy loop: math functions and string.byte.
local s = "the quick brown fox jumps over the lazy dog"
local n = #s
local sum = 0
for i = 1, 3000000 do
    local x = i * 0.001
    sum = sum + math.floor(x) + math.abs(math.sin(x)) + math.sqrt(x) + math.max(x, 1) + math.min(x, 2)
    sum = sum + string.byte(s, i % n + 1)
end
return math.floor(sum)
