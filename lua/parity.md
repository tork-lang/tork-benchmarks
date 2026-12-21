# Lua to Tork

How the Lua 5.5 features the workloads use are written in Tork. Lua's
source is in `src/`; Tork's own documentation is in its repository's
`docs/`.

| Lua | Tork |
|---|---|
| `local x = 1`, `local x <const> = 1` | `var x = 1`, `let x = 1` |
| `function f(a) ... end`, `local function f()` | `func f(_ a: Double) { }` |
| `function t:m()` / `obj:m()` | `func t.m(self) { }` / `obj.m()` |
| `function(x) return x end` | `{ x in x }` |
| `if ... then ... elseif ... else ... end` | `if ... { } else if ... { } else { }` |
| `for i = a, b, s do` | `for i in a...b`, `stride(from:to:by:)` |
| `for k, v in pairs(t) do`, `ipairs(t)` | `for (k, v) in t`, `for x in xs` |
| `goto continue` | `continue` |
| `a // b` | `a ~/ b` |
| `~=`, `and`, `or`, `not` | `!=`, `&&`, `\|\|`, `!` |
| integers and floats as one number type with subtypes | `Double` and a separate 64-bit `Int` (`42i`, the `integer` library) |
| `& \| ~ << >>` on integers | `bit32` and `integer` library functions |
| `{1, 2}`, `{x = 1}`, `{[k] = v}` | `[1, 2]`, `[x: 1]`, `[(k): v]` |
| metatables, every metamethod | the same, plus declaration sugar in types |
| `error`, `pcall`, `xpcall` | the same, plus `throw`, `do`/`catch`, `try?` |
| coroutines | the `coroutine` library, plus `async`/`await` and `task` |
| `require("name")` through `package.path` | `import "./name" as Name`, `require(path)` |
| `io`, `os` files and processes | the System battery |
| `string.pack`, byte tables | `buffer` |
| `{x, y, z}` tables for vectors | the native `vector` type |
| `__gc` finalizers | `deinit` in classes |
| `<close>` variables | `do`/`catch` with explicit cleanup (no `defer`) |
