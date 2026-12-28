--!native
-- workloads/sort.luau with type annotations, for native code.
-- Sorting numbers, strings and records with an order function.
type Rec = { key: number, id: number }

local total = 0
for round = 1, 10 do
    local nums: { number }, strs: { string }, recs: { Rec } = {}, {}, {}
    local x = round
    for i = 1, 50000 do
        x = (x * 1103515245 + 12345) % 2147483648
        nums[i] = x % 100000
        strs[i] = "s" .. (x % 9973)
        recs[i] = { key = x % 1000, id = i }
    end
    table.sort(nums)
    table.sort(strs)
    table.sort(recs, function(a: Rec, b: Rec) return a.key < b.key end)
    total = total + nums[1] + nums[50000] + #strs[25000] + recs[1].key + recs[50000].key
end
return total
