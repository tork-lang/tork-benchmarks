def run():
    size = 1000
    inside = 0
    inv = 2.0 / size
    for y in range(size):
        ci = y * inv - 1.0
        for x in range(size):
            cr = x * inv - 1.5
            zr = 0.0
            zi = 0.0
            for _ in range(50):
                zr2 = zr * zr
                zi2 = zi * zi
                if zr2 + zi2 > 4.0:
                    break
                zi = 2.0 * zr * zi + ci
                zr = zr2 - zi2 + cr
            else:
                inside += 1
    return inside
