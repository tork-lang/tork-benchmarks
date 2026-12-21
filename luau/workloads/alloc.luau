-- Short-lived object allocation.
local keep = {}
local sum = 0
for i = 1, 5000000 do
    local p = { x = i, y = i * 2, z = i % 3 }
    sum = sum + p.x - p.y + p.z
    if i % 1000 == 0 then
        keep[#keep + 1] = p
    end
end
return sum + #keep
