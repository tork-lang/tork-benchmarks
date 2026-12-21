-- Buffer access: typed writes and reads, strings and copies, over a byte
-- array (Lua has no buffer type): a table of bytes from index 0, with
-- little-endian integers through bit operations and doubles through
-- string.pack and string.byte.
local spack, sbyte, schar, unpack = string.pack, string.byte, string.char, table.unpack

local function writeu32(b, o, v)
    v = v & 0xFFFFFFFF
    b[o], b[o + 1], b[o + 2], b[o + 3] = v & 0xFF, (v >> 8) & 0xFF, (v >> 16) & 0xFF, v >> 24
end

local function readu32(b, o)
    return b[o] | (b[o + 1] << 8) | (b[o + 2] << 16) | (b[o + 3] << 24)
end

local function writef64(b, o, v)
    b[o], b[o + 1], b[o + 2], b[o + 3], b[o + 4], b[o + 5], b[o + 6], b[o + 7] = sbyte(spack("<d", v), 1, 8)
end

local function readi16(b, o)
    local v = b[o] | (b[o + 1] << 8)
    if v >= 0x8000 then
        v = v - 0x10000
    end
    return v
end

local function readstring(b, o, n)
    return schar(unpack(b, o, o + n - 1))
end

local n = 65536
local b = {}
for i = 0, n * 4 - 1 do
    b[i] = 0
end
local total = 0
for round = 1, 20 do
    for i = 0, n - 1 do
        writeu32(b, i * 4, i * round)
    end
    for i = 0, n - 1 do
        total = total + readu32(b, i * 4) % 1000
    end
    for i = 0, n * 4 - 1, 8 do
        writef64(b, i, i / 3)
        total = total + readi16(b, i) + b[i + 1]
    end
    for i = 0, 1000 do
        total = total + #readstring(b, i * 16, 16)
    end
    table.move(b, n, 2 * n - 1, 0)
end
return total
