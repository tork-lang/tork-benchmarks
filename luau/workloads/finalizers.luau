-- Objects holding a resource that must be released: Luau has no finalizer
-- for tables, so each one is released by an explicit Destroy() when the
-- program is done with it.
local Handle = {}
Handle.__index = Handle

local released = 0

function Handle.new(id)
    return setmetatable({ id = id, size = id % 7, open = true }, Handle)
end

function Handle:Destroy()
    if self.open then
        self.open = false
        released += self.size
    end
end

local used = 0
for i = 1, 300000 do
    local h = Handle.new(i)
    used += h.size
    h:Destroy()
end
return used
