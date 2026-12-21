-- Coroutine ping-pong through resume and yield.
local producer = coroutine.create(function()
    local i = 0
    while true do
        i = i + 1
        coroutine.yield(i)
    end
end)

local consumer = coroutine.wrap(function()
    local sum = 0
    while true do
        local x = coroutine.yield(sum)
        sum = sum + x
    end
end)

consumer()
local last = 0
for _ = 1, 2000000 do
    local _, v = coroutine.resume(producer)
    last = consumer(v)
end
return last
