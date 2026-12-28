def run():
    n = 200000
    keys = [f"key{i}" for i in range(1, n + 1)]
    total = 0
    for _ in range(5):
        m = {}
        for i in range(n):
            m[keys[i]] = i + 1
        for i in range(n):
            total += m[keys[i]]
        h = {}
        for i in range(1, n + 1):
            h[i * 7.5] = i
        for i in range(1, n + 1):
            total += h[i * 7.5]
        to_del = [k for k, v in m.items() if v % 1000 == 0]
        for k in to_del:
            del m[k]
    return total
