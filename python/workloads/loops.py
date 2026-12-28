import math


def run():
    s = 0
    for i in range(1, 20000001):
        s += (i % 7) * 2 - 1
    x = 0.5
    for _ in range(10000000):
        x = x * 1.0000001 + 0.25
        x = x - 0.25
    return s + math.floor(x)
