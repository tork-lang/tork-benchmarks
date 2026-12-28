import math


def entry(i, j):
    ij = i + j - 1
    return 1.0 / (ij * (ij - 1) * 0.5 + i)


def av(x, y, n):
    for i in range(1, n + 1):
        a = 0.0
        for j in range(1, n + 1):
            a += x[j - 1] * entry(i, j)
        y[i - 1] = a


def atv(x, y, n):
    for i in range(1, n + 1):
        a = 0.0
        for j in range(1, n + 1):
            a += x[j - 1] * entry(j, i)
        y[i - 1] = a


def run():
    n = 600
    u = [1.0] * n
    v = [0.0] * n
    t = [0.0] * n
    for _ in range(10):
        av(u, t, n)
        atv(t, v, n)
        av(v, t, n)
        atv(t, u, n)
    vBv = 0.0
    vv = 0.0
    for i in range(n):
        vBv += u[i] * v[i]
        vv += v[i] * v[i]
    return "%.9f" % math.sqrt(vBv / vv)
