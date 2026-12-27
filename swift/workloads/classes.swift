class Vec {
    var x: Double
    var y: Double
    init(x: Double = 0.0, y: Double = 0.0) { self.x = x; self.y = y }
    func add(_ o: Vec) -> Vec { Vec(x: x + o.x, y: y + o.y) }
    func dot(_ o: Vec) -> Double { x * o.x + y * o.y }
}

class Shape {
    var pos: Vec
    var hits: Double = 0.0
    init(x: Double, y: Double) { pos = Vec(x: x, y: y) }
    func hit(_ n: Double) { hits += n }
    func area() -> Double { 0.0 }
}

class Circle: Shape {
    var r: Double
    init(x: Double, y: Double, r: Double) {
        self.r = r
        super.init(x: x, y: y)
    }
    override func area() -> Double { 3.0 * r * r }
}

func benchRun() -> String {
    var total = 0.0
    let origin = Vec(x: 1, y: 2)
    for i in 1...1_000_000 {
        let c: Shape = Circle(x: Double(i % 7), y: Double(i % 5), r: Double(i % 3))
        c.hit(2)
        c.hit(Double(i % 4))
        let p = c.pos.add(origin)
        total += c.area() + c.hits + p.dot(origin)
    }
    return String(Int(total))
}
