-- Objects holding a resource that must be released, each one by an
-- explicit Destroy() when the program is done with it, as Tork's deinit
-- and Luau's version do the same work.
local Handle = {}
Handle.__index = Handle

local released = 0

function Handle.new(id)
    return setmetatable({ id = id, size = id % 7, open = true }, Handle)
end

function Handle:Destroy()
    if self.open then
        self.open = false
        released = released + self.size
    end
end

local used = 0
for i = 1, 300000 do
    local h = Handle.new(i)
    used = used + h.size
    h:Destroy()
end
return used
