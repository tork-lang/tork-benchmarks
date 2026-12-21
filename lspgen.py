"""Writes the same package of about 10K lines in Tork and in Luau for the
language server benchmark: modules of typed units (as
checkgen.py's) and a main file that imports each module and uses it.

    python3 lspgen.py <dir> [modules] [units]
"""
import os
import sys

TORK = """public class P{m}x{i} {{
    var x: Double = 0
    var y: Double = 0
    func length() -> Double {{ Math.sqrt(x * x + y * y) }}
    func add(_ o: P{m}x{i}) -> P{m}x{i} {{ P{m}x{i}(x: x + o.x, y: y + o.y) }}
    func scaled(_ k: Double) -> P{m}x{i} {{ P{m}x{i}(x: x * k, y: y * k) }}
}}

public func work{i}(_ n: Double, _ names: [String]) -> Double {{
    var total: Double = 0
    for k in 1...n {{
        let p: P{m}x{i} = P{m}x{i}(x: k, y: k * 2)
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

LUAU = """export type P{m}x{i} = {{ x: number, y: number }}
local P{m}x{i} = {{}}
function P{m}x{i}.new(x: number, y: number): P{m}x{i} return {{ x = x, y = y }} end
function P{m}x{i}.length(p: P{m}x{i}): number return math.sqrt(p.x * p.x + p.y * p.y) end
function P{m}x{i}.add(p: P{m}x{i}, o: P{m}x{i}): P{m}x{i} return P{m}x{i}.new(p.x + o.x, p.y + o.y) end
function P{m}x{i}.scaled(p: P{m}x{i}, k: number): P{m}x{i} return P{m}x{i}.new(p.x * k, p.y * k) end


function M.work{i}(n: number, names: {{ string }}): number
    local total: number = 0
    for k = 1, n do
        local p: P{m}x{i} = P{m}x{i}.new(k, k * 2)
        total += P{m}x{i}.length(P{m}x{i}.add(p, P{m}x{i}.scaled(p, 0.5)))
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
    modules = int(sys.argv[2]) if len(sys.argv) > 2 else 20
    units = int(sys.argv[3]) if len(sys.argv) > 3 else 22
    for ext in ("tork", "luau"):
        os.makedirs(os.path.join(out, ext), exist_ok=True)
    for m in range(modules):
        with open(os.path.join(out, "tork", "m%d.tork" % m), "w") as f:
            f.write("import Math\n")
            for i in range(units):
                f.write(TORK.format(m=m, i=i))
        with open(os.path.join(out, "luau", "m%d.luau" % m), "w") as f:
            f.write("--!strict\nlocal M = {}\n\n")
            for i in range(units):
                f.write(LUAU.format(m=m, i=i))
            f.write("return M\n")
    with open(os.path.join(out, "tork", "main.tork"), "w") as f:
        for m in range(modules):
            f.write('import "./m%d" as M%d\n' % (m, m))
        f.write("\nfunc total() -> Double {\n    var t: Double = 0\n")
        for m in range(modules):
            f.write('    t += M%d.work0(3, ["a"]) + M%d.work1(2, ["b"])\n' % (m, m))
        f.write("    return t\n}\nprint(total())\n")
    with open(os.path.join(out, "luau", "main.luau"), "w") as f:
        f.write("--!strict\n")
        for m in range(modules):
            f.write('local M%d = require("./m%d")\n' % (m, m))
        f.write("\nlocal function total(): number\n    local t: number = 0\n")
        for m in range(modules):
            f.write('    t += M%d.work0(3, {"a"}) + M%d.work1(2, {"b"})\n' % (m, m))
        f.write("    return t\nend\nprint(total())\n")


if __name__ == "__main__":
    main()
