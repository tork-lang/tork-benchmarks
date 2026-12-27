def bottom_up(depth):
    if depth == 0:
        return None
    d = depth - 1
    return (bottom_up(d), bottom_up(d))


def check(tree):
    if tree is not None:
        return 1 + check(tree[0]) + check(tree[1])
    return 1


def run():
    max_depth = 15
    total = check(bottom_up(max_depth + 1))
    long_lived = bottom_up(max_depth)
    for depth in range(4, max_depth + 1, 2):
        iterations = 1 << (max_depth - depth + 4)
        for _ in range(iterations):
            total += check(bottom_up(depth))
    return total + check(long_lived)
