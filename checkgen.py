"""Writes the same typed program in Tork and in Luau for the type checker
benchmark: units of a class with methods and a function
using it with arrays, maps, optionals and loops, every value annotated.
Both versions check with no errors (Luau's in --!strict).

    python3 checkgen.py <dir> [units]
"""
import os
import sys

TORK = """class Point{i} {{
    var x: Double = 0
    var y: Double = 0
    func length() -> Double {{ Math.sqrt(x * x + y * y) }}
    func add(_ o: Point{i}) -> Point{i} {{ Point{i}(x: x + o.x, y: y + o.y) }}
    func scaled(_ k: Double) -> Point{i} {{ Point{i}(x: x * k, y: y * k) }}
}}

func work{i}(_ n: Double, _ names: [String]) -> Double {{
    var total: Double = 0
    for k in 1...n {{
        let p: Point{i} = Point{i}(x: k, y: k * 2)
        total += p.add(p.scaled(0.5)).length()
    }}
    for (j, s) in names.enumerated() {{
        let at: Double? = s.firstRange(of: "a")
        if let a = at {{ total += a + j }}
    }}
    let m: [String: Double] = [a: 1, b: 2]
    total += m["a"] ?? 0
    return total
}}

"""

LUAU = """type Point{i} = {{ x: number, y: number }}
local Point{i} = {{}}
function Point{i}.new(x: number, y: number): Point{i} return {{ x = x, y = y }} end
function Point{i}.length(p: Point{i}): number return math.sqrt(p.x * p.x + p.y * p.y) end
function Point{i}.add(p: Point{i}, o: Point{i}): Point{i} return Point{i}.new(p.x + o.x, p.y + o.y) end
function Point{i}.scaled(p: Point{i}, k: number): Point{i} return Point{i}.new(p.x * k, p.y * k) end


local function work{i}(n: number, names: {{ string }}): number
    local total: number = 0
    for k = 1, n do
        local p: Point{i} = Point{i}.new(k, k * 2)
        total += Point{i}.length(Point{i}.add(p, Point{i}.scaled(p, 0.5)))
    end
    for j, s in ipairs(names) do
        local at: number? = string.find(s, "a")
        if at then total += at + j end
    end
    local m: {{ [string]: number }} = {{ a = 1, b = 2 }}
    total += m["a"] or 0
    return total
end

"""


def main():
    out = sys.argv[1]
    units = int(sys.argv[2]) if len(sys.argv) > 2 else 450
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "check.tork"), "w") as f:
        f.write("import Math\n")
        for i in range(units):
            f.write(TORK.format(i=i))
        f.write("let all = [%s]\nprint(#all, all[1](3, [\"a\"]))\n" % ", ".join("work%d" % i for i in range(units)))
    with open(os.path.join(out, "check.luau"), "w") as f:
        f.write("--!strict\n")
        for i in range(units):
            f.write(LUAU.format(i=i))
        f.write("local all = {%s}\nprint(#all, all[1](3, {\"a\"}))\n" % ", ".join("work%d" % i for i in range(units)))


if __name__ == "__main__":
    main()
