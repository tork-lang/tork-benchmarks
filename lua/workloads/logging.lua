-- Logging: a million calls at a disabled level, then
-- enabled calls with metadata, through a logger written in Lua with the
-- same features (levels, metadata, lazy messages, the caller's line, a
-- handler per logger) to a counting handler.
local levels = { "trace", "debug", "info", "notice", "warning", "error", "critical" }
local rank = {}
for i, name in ipairs(levels) do
    rank[name] = i
end

local factory

local Logger = {}
Logger.__index = Logger

function Logger.new(label)
    return setmetatable({ label = label, metadata = {}, handler = factory(label), rank = 3 }, Logger)
end

function Logger:setLevel(name)
    self.rank = rank[name] or error("unknown log level '" .. tostring(name) .. "'")
end

local function write(log, level, message, metadata)
    if type(message) == "function" then
        message = message()
    end
    local fields = log.metadata
    if metadata ~= nil then
        local copy = {}
        for k, v in pairs(fields) do
            copy[k] = v
        end
        fields = copy
        for k, v in pairs(metadata) do
            fields[k] = v
        end
    end
    local info = debug.getinfo(3, "Sl")
    local source, line = info.source, info.currentline
    log.handler({
        level = level,
        label = log.label,
        message = type(message) == "string" and message or tostring(message),
        metadata = fields,
        time = os.time(),
        file = source,
        line = line,
    })
end

for i, name in ipairs(levels) do
    Logger[name] = function(log, message, metadata)
        if log.rank > i then
            return
        end
        write(log, name, message, metadata)
    end
end

local count, size = 0, 0
factory = function(label)
    return function(r)
        count = count + 1
        size = size + (#r.message + (r.metadata.id or 0))
    end
end
local log = Logger.new("bench")
log:setLevel("info")
log.metadata.service = "api"
for i = 1, 1000000 do
    log:debug("skipped")
    log:trace("skipped too")
end
for i = 1, 20000 do
    log:info("request", { id = i % 10 })
    log:warning(function()
        return "slow"
    end)
end
return count + size
