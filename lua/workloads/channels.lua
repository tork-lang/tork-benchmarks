-- Channels and task groups written over coroutines, with
-- the scheduler of tasks.lua: an unbuffered pipeline,
-- buffered fan-in and task groups.
local ready, nready = {}, 0
local current = nil

local function resume(t, ...)
    local prev = current
    current = t
    local ok, res = coroutine.resume(t.co, ...)
    current = prev
    if not ok then
        error(res)
    end
    if coroutine.status(t.co) == "dead" then
        t.done = true
        local w = t.waiters
        if w then
            for i = 1, #w do
                nready = nready + 1
                ready[nready] = w[i]
            end
            t.waiters = nil
        end
    end
end

local function spawn(f, ...)
    local t = { co = coroutine.create(f), done = false, waiters = nil }
    resume(t, ...)
    return t
end

local function defer(f, ...)
    local args = table.pack(...)
    local t = { co = coroutine.create(function()
        return f(table.unpack(args, 1, args.n))
    end), done = false, waiters = nil }
    nready = nready + 1
    ready[nready] = t
    return t
end

-- Parks the current task; wake(t, v) queues it and makes v park's result.
local function park()
    local t = current
    coroutine.yield()
    local v = t.value
    t.value = nil
    return v
end

local function wake(t, v)
    t.value = v
    nready = nready + 1
    ready[nready] = t
end

local function run()
    local spare = {}
    while nready > 0 do
        local batch, n = ready, nready
        ready, nready = spare, 0
        for i = 1, n do
            local t = batch[i]
            batch[i] = nil
            resume(t)
        end
        spare = batch
    end
end

local function newqueue()
    return { head = 1, tail = 0 }
end

local function push(q, x)
    q.tail = q.tail + 1
    q[q.tail] = x
end

local function pop(q)
    if q.head > q.tail then
        return nil
    end
    local x = q[q.head]
    q[q.head] = nil
    q.head = q.head + 1
    return x
end

local function channel(capacity)
    return { capacity = capacity or 0, buffer = newqueue(), receivers = newqueue(), senders = newqueue(), closed = false }
end

local function send(ch, v)
    local r = pop(ch.receivers)
    if r then
        wake(r, v)
        return
    end
    local b = ch.buffer
    if b.tail - b.head + 1 < ch.capacity then
        push(b, v)
        return
    end
    push(ch.senders, { task = current, value = v })
    park()
end

local function receive(ch)
    local b = ch.buffer
    if b.tail >= b.head then
        local v = pop(b)
        local s = pop(ch.senders)
        if s then
            push(b, s.value)
            wake(s.task)
        end
        return v
    end
    local s = pop(ch.senders)
    if s then
        wake(s.task)
        return s.value
    end
    if ch.closed then
        return nil
    end
    push(ch.receivers, current)
    return park()
end

local function close(ch)
    ch.closed = true
    while true do
        local r = pop(ch.receivers)
        if not r then
            break
        end
        wake(r, nil)
    end
end

-- A group: children run deferred; results are collected in completion
-- order by the task waiting in waitForAll.
local function group()
    return { done = newqueue(), pending = 0, waiter = nil }
end

local function addTask(g, f, ...)
    g.pending = g.pending + 1
    defer(function(...)
        push(g.done, f(...))
        local w = g.waiter
        if w then
            g.waiter = nil
            wake(w)
        end
    end, ...)
end

local function waitForAll(g)
    local results = {}
    while g.pending > 0 do
        if g.done.tail < g.done.head then
            g.waiter = current
            park()
        end
        g.pending = g.pending - 1
        results[#results + 1] = pop(g.done)
    end
    return results
end

-- 50000 values through an unbuffered channel.
local piped = 0
local pipe = channel()
spawn(function()
    for i = 1, 50000 do
        send(pipe, i)
    end
    close(pipe)
end)
spawn(function()
    while true do
        local x = receive(pipe)
        if x == nil then
            break
        end
        piped = piped + x
    end
end)

-- Four producers of 10000 values into a channel of 64, one consumer.
local fanned = 0
local fan = channel(64)
local producers = 4
for p = 1, 4 do
    spawn(function(id)
        for i = 1, 10000 do
            send(fan, id * i)
        end
        producers = producers - 1
        if producers == 0 then
            close(fan)
        end
    end, p)
end
spawn(function()
    while true do
        local x = receive(fan)
        if x == nil then
            break
        end
        fanned = fanned + (x % 7)
    end
end)

-- 500 groups of 20 children, each joined in completion order.
local grouped = 0
spawn(function()
    for r = 1, 500 do
        local g = group()
        for i = 1, 20 do
            addTask(g, function(a, b)
                return a * b
            end, r, i)
        end
        for _, x in ipairs(waitForAll(g)) do
            grouped = grouped + x
        end
    end
end)

run()
return piped + fanned + grouped
