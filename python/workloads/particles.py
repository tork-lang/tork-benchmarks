class Particle:
    __slots__ = ("x", "y", "vx", "vy")

    def __init__(self, x, y, vx, vy):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy


def run():
    ps = [
        Particle((i % 100) * 0.5, (i // 100) * 0.5, ((i % 17) - 8) * 1.25, ((i % 13) - 6) * 1.25)
        for i in range(10000)
    ]
    dt = 1.0 / 60.0
    grav = 9.81 * dt
    for _ in range(500):
        for p in ps:
            vx = p.vx * 0.999
            vy = (p.vy - grav) * 0.999
            x = p.x + vx * dt
            y = p.y + vy * dt
            if y < 0.0:
                y = -y
                vy = -vy * 0.8
            if x < 0.0:
                x = -x
                vx = -vx * 0.8
            elif x > 100.0:
                x = 200.0 - x
                vx = -vx * 0.8
            p.x = x
            p.y = y
            p.vx = vx
            p.vy = vy
    return "%.4f" % sum(p.x + p.y for p in ps)
