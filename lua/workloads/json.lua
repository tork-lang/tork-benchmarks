-- JSON decode and encode with rxi/json.lua, the pure-Lua
-- reference: bench.py prepends the library, fetched
-- into build/bench/json, as `local json`. The document is 400 records,
-- decoded and encoded 20 times.
local parts = {}
for i = 1, 400 do
    parts[#parts + 1] = string.format(
        '{"id":%d,"name":"user %d","active":%s,"score":%d.5,"tags":["a","b%d"],"address":{"city":"City \\"%d\\"","zip":"%05d"}}',
        i, i, i % 2 == 0 and "true" or "false", i, i, i, i)
end
local text = "[" .. table.concat(parts, ",") .. "]"
local total = 0
for _ = 1, 20 do
    local doc = json.decode(text)
    local out = json.encode(doc)
    total = total + #doc + #out + doc[400].address.zip:len()
end
return total
