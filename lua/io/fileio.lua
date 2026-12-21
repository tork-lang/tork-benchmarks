-- File I/O throughput through Lua's io library: 32 MB in 64 KB chunks
-- written and read back, then 200000 formatted lines written and read line
-- by line. The script times its own work with the host's monotonic clock
-- (os.clock is processor time in Lua).
local dir = ...
local clock = bench_clock
local path = dir .. "/fileio.tmp"
local chunk = string.rep("x", 65536)
local t0 = clock()
local w = assert(io.open(path, "wb"))
for _ = 1, 512 do w:write(chunk) end
w:close()
local r = assert(io.open(path, "rb"))
local total = 0
while true do
    local s = r:read(65536)
    if s == nil then break end
    total = total + #s
end
r:close()
w = assert(io.open(path, "wb"))
for i = 1, 200000 do w:write(string.format("line %d\n", i)) end
w:close()
r = assert(io.open(path, "rb"))
local lines = 0
while r:read("l") ~= nil do lines = lines + 1 end
r:close()
local ns = (clock() - t0) * 1e9
os.remove(path)
print(string.format("{\"fileio_ns\":%.0f,\"result\":\"%d\"}", ns, total + lines))
