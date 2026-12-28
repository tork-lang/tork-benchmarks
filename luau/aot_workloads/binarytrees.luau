--!native
-- workloads/binarytrees.luau with type annotations, for native code.
-- Allocation-heavy recursive trees.
type Tree = { Tree }

local function bottomUp(depth: number): Tree
    if depth == 0 then
        return {}
    end
    depth = depth - 1
    return { bottomUp(depth), bottomUp(depth) }
end

local function check(tree: Tree): number
    if tree[1] then
        return 1 + check(tree[1]) + check(tree[2])
    end
    return 1
end

local maxDepth = 15
local total = check(bottomUp(maxDepth + 1))
local longLived = bottomUp(maxDepth)
for depth = 4, maxDepth, 2 do
    local iterations = 2 ^ (maxDepth - depth + 4)
    for _ = 1, iterations do
        total = total + check(bottomUp(depth))
    end
end
return total + check(longLived)
