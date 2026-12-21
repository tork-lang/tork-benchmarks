-- File I/O throughput: the twin of fileio.tork, through the
-- host's C binding File (luau/host.cpp), which wraps FILE as System's
-- FileHandle does.
local dir = ...
local path = dir .. "/fileio.tmp"
local chunk = string.rep("x", 65536)
local t0 = os.clock()
local w = File.open(path, "w")
for _ = 1, 512 do w:write(chunk) end
w:close()
local r = File.open(path, "r")
local total = 0
while true do
    local s = r:read(65536)
    if s == nil then break end
    total += #s
end
r:close()
w = File.open(path, "w")
for i = 1, 200000 do w:write(string.format("line %d\n", i)) end
w:close()
r = File.open(path, "r")
local lines = 0
while r:readLine() ~= nil do lines += 1 end
r:close()
local ns = (os.clock() - t0) * 1e9
File.remove(path)
print(string.format("{\"fileio_ns\":%.0f,\"result\":\"%d\"}", ns, total + lines))
