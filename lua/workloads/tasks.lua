-- Many tasks spawning, switching and awaiting: a scheduler (spawn, yield
-- to the next step, await) written over coroutines, as programs without an
-- engine scheduler do.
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
        t.result = res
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
    local t = { co = coroutine.create(f), done = false, result = nil, waiters = nil }
    resume(t, ...)
    return t
end

local function yield()
    nready = nready + 1
    ready[nready] = current
    coroutine.yield()
end

local function await(t)
    if not t.done then
        local w = t.waiters
        if not w then
            w = {}
            t.waiters = w
        end
        w[#w + 1] = current
        coroutine.yield()
    end
    return t.result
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

-- 2000 workers taking turns for 50 rounds, joined by one task.
local workers = {}
for i = 1, 2000 do
    workers[i] = spawn(function(id)
        local s = 0
        for r = 1, 50 do
            s = s + (id * r)
            yield()
        end
        return s
    end, i)
end
local total = 0
spawn(function()
    for i = 1, #workers do
        total = total + (await(workers[i]))
    end
end)

-- 100000 short tasks, each spawned and awaited by another.
local short = 0
spawn(function()
    for i = 1, 100000 do
        local t = spawn(function(x)
            return x * 2
        end, i)
        short = short + (await(t))
    end
end)

run()
return total + short
