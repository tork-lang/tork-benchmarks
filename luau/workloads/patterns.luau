-- Pattern matching: find, match, gmatch and gsub over generated text.
local words = {}
for i = 1, 3000 do
    words[i] = "user" .. i .. (i % 7 == 0 and "@mail.example.com" or "") .. " key" .. (i % 13) .. "=v" .. i
end
local text = table.concat(words, " ")
local total = 0
for round = 1, 20 do
    for k, v in string.gmatch(text, "(%a+%d+)=(%w+)") do
        total = total + #k + #v
    end
    for mail in string.gmatch(text, "[%w%.]+@[%w%.]+%.%a+") do
        total = total + #mail
    end
    local s, n = string.gsub(text, "%d+", "#")
    total = total + #s + n
    local pos = 1
    while true do
        local a, b = string.find(text, "key1%d", pos)
        if not a then break end
        total = total + a
        pos = b + 1
    end
    total = total + #(string.match(text, "user(%d+)@") or "")
end
return total
