--!native
-- workloads/strings.luau with type annotations, for native code.
-- String building: concatenation, formatting, table.concat.
local total = 0
for round = 1, 40 do
    local parts: { string } = {}
    for i = 1, 20000 do
        parts[#parts + 1] = "item" .. i .. ":" .. (i * round)
    end
    local s = table.concat(parts, ",")
    total = total + #s
    local f: { string } = {}
    for i = 1, 5000 do
        f[i] = string.format("%d-%s-%.2f", i, "x", i / 3)
    end
    total = total + #table.concat(f)
    local acc = ""
    for i = 1, 2000 do
        acc = acc .. string.char(65 + i % 26)
    end
    total = total + #acc + #string.upper(acc)
end
return total
