-- Calls of a library's function that leave out settings, naming the ones
-- they pass in an options table. The function is read from a table, as
-- from another module.
local function text(content, opts)
    return content + (opts.style or 0) + (opts.width or 0)
end

local lib = { text = text }
local draw = lib.text
local sum = 0
for i = 1, 10000000 do
    sum = sum + draw(i, { width = 2 }) + draw(i, { style = 1 })
end
return sum
