"""Generates equivalent Tork, Luau and Lua programs for the front-end
benchmarks: the same random functions, statements and expressions, written
idiomatically in each language. Deterministic for a given seed. The Lua
program is the Luau one with Lua's spellings: compound assignments written
out, interpolated strings as concatenation, and iteration through pairs.

    python3 frontgen.py <out dir> [functions]
"""
import os
import random
import re
import sys


class Gen:
    def __init__(self, seed):
        self.r = random.Random(seed)
        self.tork = []
        self.luau = []

    def emit(self, depth, tork, luau):
        pad = "    " * depth
        self.tork.append(pad + tork)
        self.luau.append(pad + luau)

    # Expressions: (tork, luau) pairs.
    def atom(self, names):
        r = self.r.random()
        if r < 0.45 and names:
            n = self.r.choice(names)
            return n, n
        if r < 0.7:
            v = str(self.r.choice([0, 1, 2, 10, 255, 3.5, 0.25, 1000, 42]))
            return v, v
        if r < 0.8:
            s = '"%s"' % self.r.choice(["a", "name", "hello world", "x_1", "key"])
            return s, s
        if r < 0.9 and names:
            n = self.r.choice(names)
            f = self.r.choice(["x", "y", "count", "value"])
            return "%s.%s" % (n, f), "%s.%s" % (n, f)
        if names:
            n, i = self.r.choice(names), self.r.choice(names)
            return "%s[%s]" % (n, i), "%s[%s]" % (n, i)
        return "1", "1"

    def expr(self, names, depth=0):
        r = self.r.random()
        if depth > 2 or r < 0.35:
            return self.atom(names)
        if r < 0.65:
            op = self.r.choice(["+", "-", "*", "/", "%", ".."])
            a, b = self.expr(names, depth + 1), self.expr(names, depth + 1)
            return "%s %s %s" % (a[0], op, b[0]), "%s %s %s" % (a[1], op, b[1])
        if r < 0.75:
            a = self.expr(names, depth + 1)
            return "(%s)" % a[0], "(%s)" % a[1]
        if r < 0.85 and self.funcs:
            f = self.r.choice(self.funcs)
            args = [self.expr(names, depth + 1) for _ in range(self.r.randint(0, 3))]
            return ("M.%s(%s)" % (f, ", ".join(a[0] for a in args)),
                    "M.%s(%s)" % (f, ", ".join(a[1] for a in args)))
        if r < 0.92 and names:
            n = self.r.choice(names)
            m = self.r.choice(["update", "get", "push"])
            a = self.expr(names, depth + 1)
            return "%s.%s(%s)" % (n, m, a[0]), "%s:%s(%s)" % (n, m, a[1])
        if names:
            n = self.r.choice(names)
            return "#%s" % n, "#%s" % n
        return self.atom(names)

    def cond(self, names):
        a, b = self.expr(names, 1), self.expr(names, 1)
        op = self.r.choice(["<", "<=", "==", ">"])
        c = "%s %s %s" % (a[0], op, b[0]), "%s %s %s" % (a[1], op, b[1])
        if self.r.random() < 0.3:
            d = self.atom(names)
            return "%s && %s" % (c[0], d[0]), "%s and %s" % (c[1], d[1])
        if self.r.random() < 0.15:
            d = self.atom(names)
            return "!%s || %s" % (d[0], c[0]), "not %s or %s" % (d[1], c[1])
        return c

    def block(self, names, depth, n):
        names = list(names)
        for _ in range(n):
            self.stmt(names, depth)

    def stmt(self, names, depth):
        r = self.r.random()
        if r < 0.25 or not names:
            v = "v%d" % len(names)
            e = self.expr(names)
            self.emit(depth, "var %s = %s" % (v, e[0]), "local %s = %s" % (v, e[1]))
            names.append(v)
        elif r < 0.35:
            v = "t%d" % len(names)
            items = [self.atom(names) for _ in range(self.r.randint(1, 5))]
            if self.r.random() < 0.5:
                self.emit(depth, "let %s = [%s]" % (v, ", ".join(a[0] for a in items)),
                          "local %s = {%s}" % (v, ", ".join(a[1] for a in items)))
            else:
                keys = ["x", "y", "count", "value", "name"][: len(items)]
                self.emit(depth, "let %s = [%s]" % (v, ", ".join("%s: %s" % (k, a[0]) for k, a in zip(keys, items))),
                          "local %s = {%s}" % (v, ", ".join("%s = %s" % (k, a[1]) for k, a in zip(keys, items))))
            names.append(v)
        elif r < 0.5 and [n for n in names if n[0] in "vabc"]:
            n = self.r.choice([n for n in names if n[0] in "vabc"])
            e = self.expr(names)
            op = self.r.choice(["=", "+=", "-="])
            self.emit(depth, "%s %s %s" % (n, op, e[0]), "%s %s %s" % (n, op, e[1]))
        elif r < 0.6 and depth < 4:
            c = self.cond(names)
            self.emit(depth, "if %s {" % c[0], "if %s then" % c[1])
            self.block(names, depth + 1, self.r.randint(1, 3))
            if self.r.random() < 0.4:
                self.emit(depth, "} else {", "else")
                self.block(names, depth + 1, self.r.randint(1, 2))
            self.emit(depth, "}", "end")
        elif r < 0.67 and depth < 4:
            hi = self.atom(names)
            i = "i%d" % depth
            self.emit(depth, "for %s in 0..<%s {" % (i, hi[0]), "for %s = 0, %s - 1 do" % (i, hi[1]))
            self.block(names + [i], depth + 1, self.r.randint(1, 3))
            self.emit(depth, "}", "end")
        elif r < 0.72 and depth < 4:
            n = self.r.choice(names)
            self.emit(depth, "for (k%d, x%d) in %s {" % (depth, depth, n),
                      "for k%d, x%d in %s do" % (depth, depth, n))
            self.block(names + ["k%d" % depth, "x%d" % depth], depth + 1, self.r.randint(1, 2))
            self.emit(depth, "}", "end")
        elif r < 0.77 and depth < 4:
            c = self.cond(names)
            self.emit(depth, "while %s {" % c[0], "while %s do" % c[1])
            self.block(names, depth + 1, self.r.randint(1, 2))
            self.emit(depth, "    break", "    break")
            self.emit(depth, "}", "end")
        elif r < 0.82:
            v = "f%d" % len(names)
            a = self.expr(["p"] + names, 1)
            self.emit(depth, "let %s = { p in p * %s }" % (v, a[0]),
                      "local %s = function(p) return p * %s end" % (v, a[1]))
            names.append(v)
        elif r < 0.87:
            a = self.atom(names)
            b = self.atom(names)
            self.emit(depth, 'let s%d = "v: \\(%s) and \\(%s)"' % (len(names), a[0], b[0]),
                      "local s%d = `v: {%s} and {%s}`" % (len(names), a[1], b[1]))
            names.append("s%d" % (len(names)))
        elif r < 0.92:
            self.emit(depth, "// %s" % self.r.choice(["update the state", "TODO", "fast path"]),
                      "-- %s" % self.r.choice(["update the state", "TODO", "fast path"]))
        else:
            e = self.expr(names)
            self.emit(depth, "print(%s)" % e[0], "print(%s)" % e[1])

    def program(self, nfuncs):
        self.funcs = []
        self.emit(0, "var M = [:]", "local M = {}")
        for i in range(nfuncs):
            name = "fn%d" % i
            params = ["a", "b", "c"][: self.r.randint(0, 3)]
            self.emit(0, "func M.%s(%s) {" % (name, ", ".join(params)),
                      "function M.%s(%s)" % (name, ", ".join(params)))
            self.block(params, 1, self.r.randint(3, 10))
            e = self.expr(params, 1)
            self.emit(1, "return %s" % e[0], "return %s" % e[1])
            self.emit(0, "}", "end")
            self.emit(0, "", "")
            self.funcs.append(name)
        self.emit(0, "return M", "return M")
        return "\n".join(self.tork) + "\n", "\n".join(self.luau) + "\n"


def lua_of(luau):
    """The Luau program in Lua's spelling, line by line."""
    out = []
    for line in luau.split("\n"):
        m = re.match(r"^(\s*)(\w+) ([+-])= (.*)$", line)
        if m:
            line = "%s%s = %s %s (%s)" % (m.group(1), m.group(2), m.group(2), m.group(3), m.group(4))
        m = re.match(r"^(\s*local s\d+ = )`v: \{(.*)\} and \{(.*)\}`$", line)
        if m:
            line = '%s"v: " .. tostring(%s) .. " and " .. tostring(%s)' % (m.group(1), m.group(2), m.group(3))
        m = re.match(r"^(\s*for k\d+, x\d+ in )(\w+)( do)$", line)
        if m:
            line = "%spairs(%s)%s" % (m.group(1), m.group(2), m.group(3))
        out.append(line)
    return "\n".join(out)


def main():
    out = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 3000
    tork, luau = Gen(20261013).program(n)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "front.tork"), "w") as f:
        f.write(tork)
    with open(os.path.join(out, "front.luau"), "w") as f:
        f.write(luau)
    with open(os.path.join(out, "front.lua"), "w") as f:
        f.write(lua_of(luau))


if __name__ == "__main__":
    main()
