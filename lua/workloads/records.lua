-- JSON-like workload: build nested records, query them, serialize them.
local function makeUser(i)
    return {
        id = i,
        name = "user" .. i,
        active = i % 3 ~= 0,
        score = i * 1.5,
        tags = { "a" .. i % 10, "b" .. i % 7, "c" .. i % 5 },
        address = { city = "city" .. i % 50, zip = 10000 + i % 9000 },
    }
end

local function encode(v, out)
    local kind = type(v)
    if kind == "table" then
        if v[1] ~= nil then
            out[#out + 1] = "["
            for i, x in ipairs(v) do
                if i > 1 then
                    out[#out + 1] = ","
                end
                encode(x, out)
            end
            out[#out + 1] = "]"
        else
            out[#out + 1] = "{"
            local first = true
            for k, x in pairs(v) do
                if not first then
                    out[#out + 1] = ","
                end
                first = false
                out[#out + 1] = '"' .. k .. '":'
                encode(x, out)
            end
            out[#out + 1] = "}"
        end
    elseif kind == "string" then
        out[#out + 1] = '"' .. v .. '"'
    else
        out[#out + 1] = tostring(v)
    end
end

local total = 0
for _ = 1, 10 do
    local users = {}
    for i = 1, 10000 do
        users[i] = makeUser(i)
    end
    local cities = {}
    for _, u in ipairs(users) do
        if u.active and u.score > 100 then
            local c = u.address.city
            cities[c] = (cities[c] or 0) + #u.tags
        end
    end
    for _, n in pairs(cities) do
        total = total + n
    end
    local out = {}
    encode(users, out)
    total = total + #table.concat(out)
end
return total
