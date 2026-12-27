-- Buffer access: typed writes and reads, strings and copies using LuaJIT FFI.
local ffi = require("ffi")
local bit = require("bit")

local n = 65536
local b = ffi.new("uint8_t[?]", n * 4)
local u32 = ffi.cast("uint32_t*", b)
local f64 = ffi.cast("double*", b)
local i16 = ffi.cast("int16_t*", b)

local total = 0
for round = 1, 20 do
    for i = 0, n - 1 do
        u32[i] = i * round
    end
    for i = 0, n - 1 do
        total = total + (tonumber(u32[i]) % 1000)
    end
    for i = 0, n * 4 - 1, 8 do
        f64[i / 8] = i / 3
        total = total + i16[i / 2] + b[i + 1]
    end
    for i = 0, 1000 do
        total = total + #ffi.string(b + i * 16, 16)
    end
    ffi.copy(b, b + n, n)
end
return total
