-- Dispatch on string commands and on enum-style string cases, with
-- if/elseif chains.
local commands = { "move", "jump", "run", "idle", "attack", "defend", "crouch", "swim", "fly", "climb", "dash", "rest" }
local states = { "idle", "walking", "running", "jumping", "falling", "dead" }

local function command(c, n)
    if c == "move" then
        return n + 1
    elseif c == "jump" then
        return n + 2
    elseif c == "run" then
        return n * 2
    elseif c == "idle" then
        return n
    elseif c == "attack" then
        return n - 3
    elseif c == "defend" then
        return n + 4
    elseif c == "crouch" then
        return n - 1
    elseif c == "swim" then
        return n + 5
    elseif c == "fly" then
        return n + 6
    elseif c == "climb" then
        return n - 2
    elseif c == "dash" then
        return n + 7
    else
        return 0
    end
end

local function speed(s)
    if s == "idle" then
        return 0
    elseif s == "walking" then
        return 1
    elseif s == "running" then
        return 3
    elseif s == "jumping" then
        return 2
    elseif s == "falling" then
        return 4
    else
        return -1
    end
end

local total = 0
local nc, ns = #commands, #states
for i = 1, 3000000 do
    total = command(commands[i % nc + 1], total) % 1000003 + speed(states[i % ns + 1])
end
return total
