-- Buffer access: typed writes and reads, strings and copies.
local n = 65536
local b = buffer.create(n * 4)
local total = 0
for round = 1, 20 do
    for i = 0, n - 1 do
        buffer.writeu32(b, i * 4, i * round)
    end
    for i = 0, n - 1 do
        total = total + buffer.readu32(b, i * 4) % 1000
    end
    for i = 0, n * 4 - 1, 8 do
        buffer.writef64(b, i, i / 3)
        total = total + buffer.readi16(b, i) + buffer.readu8(b, i + 1)
    end
    for i = 0, 1000 do
        total = total + #buffer.readstring(b, i * 16, 16)
    end
    buffer.copy(b, 0, b, n, n)
end
return total
