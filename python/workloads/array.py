def run():
    total = 0
    for _ in range(10):
        t = []
        for i in range(1, 1000001):
            t.append(i)
        n = len(t)
        for i in range(n):
            total += t[i]
        for v in t:
            total -= v
        for v in t:
            total += v % 2
    return total
