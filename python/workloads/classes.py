class Vec:
    __slots__ = ("x", "y")

    def __init__(self, x=0.0, y=0.0):
        self.x = x
        self.y = y

    def add(self, o):
        return Vec(self.x + o.x, self.y + o.y)

    def dot(self, o):
        return self.x * o.x + self.y * o.y


class Shape:
    __slots__ = ("pos", "hits")

    def __init__(self, x, y):
        self.pos = Vec(x, y)
        self.hits = 0.0

    def hit(self, n):
        self.hits += n

    def area(self):
        return 0.0


class Circle(Shape):
    __slots__ = ("r",)

    def __init__(self, x, y, r):
        super().__init__(x, y)
        self.r = r

    def area(self):
        return 3.0 * self.r * self.r


def run():
    total = 0.0
    origin = Vec(1.0, 2.0)
    for i in range(1, 1000001):
        c = Circle(float(i % 7), float(i % 5), float(i % 3))
        c.hit(2.0)
        c.hit(float(i % 4))
        p = c.pos.add(origin)
        total += c.area() + c.hits + p.dot(origin)
    return int(total)
