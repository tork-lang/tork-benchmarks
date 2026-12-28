--!native
-- workloads/map.luau with type annotations, for native code.
-- Hash insert and lookup with string and number keys.
local n = 200000
local keys: { string } = table.create(n)
for i = 1, n do
    keys[i] = "key" .. i
end
local sum = 0
for _ = 1, 5 do
    local m: { [string]: number } = {}
    for i = 1, n do
        m[keys[i]] = i
    end
    for i = 1, n do
        sum = sum + m[keys[i]]
    end
    local h: { [number]: number } = {}
    for i = 1, n do
        h[i * 7.5] = i
    end
    for i = 1, n do
        sum = sum + h[i * 7.5]
    end
    for k, v in m do
        if v % 1000 == 0 then
            m[k] = nil
        end
    end
end
return sum
