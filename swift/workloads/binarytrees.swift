final class TreeNode {
    let left: TreeNode?
    let right: TreeNode?
    init(_ l: TreeNode?, _ r: TreeNode?) {
        self.left = l
        self.right = r
    }
}

func bottomUp(_ depth: Int) -> TreeNode {
    if depth == 0 { return TreeNode(nil, nil) }
    let d = depth - 1
    return TreeNode(bottomUp(d), bottomUp(d))
}

func checkTree(_ node: TreeNode) -> Int {
    if let l = node.left, let r = node.right {
        return 1 + checkTree(l) + checkTree(r)
    }
    return 1
}

func benchRun() -> String {
    let maxDepth = 15
    var total = checkTree(bottomUp(maxDepth + 1))
    let longLived = bottomUp(maxDepth)
    var depth = 4
    while depth <= maxDepth {
        let iterations = 1 << (maxDepth - depth + 4)
        for _ in 0..<iterations {
            total += checkTree(bottomUp(depth))
        }
        depth += 2
    }
    return String(total + checkTree(longLived))
}
