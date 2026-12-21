# Luau to Tork

How each Luau 0.741 feature (the source in `src/`) is written in Tork, so
the benchmark workloads in both languages do the same work. Tork's own
documentation is in its repository's `docs/`.

---

## 1. Language

| Luau | Tork |
|---|---|
| `local x = 1` | `var x = 1` |
| `local x <const> = 1` / `const x = 1` | `let x = 1` |
| global assignment `x = 1`, `_G` | `x = 1`, `_G` |
| `local function f() end` | `func f() { }` |
| `function t.f() end` | `func t.f() { }` |
| `function t:m() end` | `func t.m(self) { }` |
| anonymous `function(x) ... end` | `{ x in ... }` |
| varargs `...`, `select("#", ...)` | bare `...` parameter and expression |
| multiple returns, `return a, b` | `return (a, b)` or `return a, b` |
| multiple-result expansion in calls and table constructors, `(f())` truncation | same rules |
| `obj:m(args)` | `obj.m(args)` |
| `obj.f(args)` on a value | `(obj.f)(args)` |
| `if ... then ... elseif ... else ... end` | `if ... { } else if ... { } else { }` |
| if-expression `if c then a else b` | `c ? a : b` |
| `while ... do ... end` | `while ... { }` |
| `repeat ... until c` (body locals visible in `c`) | `repeat { } while !c` (same visibility) |
| numeric `for i = a, b, s` | `for i in a...b`, `stride(from:to:by:)` |
| generic `for k, v in t`, `pairs`, `ipairs`, `__iter` | `for (k, v) in t`, `for x in xs`, `pairs`, `ipairs` |
| `break`, `continue` | `break`, `continue` |
| `+ - * / % ^` | `+ - * / % ^` |
| `//` | `~/` |
| `..` | `..` |
| `#` | `#` |
| `== ~= < <= > >=` | `== != < <= > >=` |
| `and or not` (return operands) | `&& \|\| !` (return operands) |
| compound assignment `+= -= *= /= //= %= ^= ..=` | `+= -= *= /= ~/= %= ^= ..=` |
| string literals, escapes, `[[long]]` strings | `"..."`, `"""..."""`, `#"raw"#` |
| string interpolation `` `{x}` `` | `"\(x)"` |
| number literals, `0x`, `0b`, `_` separators | same |
| integer literals `42i` | `42i` |
| table constructors `{1, 2}`, `{x = 1}`, `{[k] = v}` | `[1, 2]`, `[x: 1]`, `[(k): v]` |
| 1-based arrays | 1-based arrays |
| metatables, `setmetatable`, `getmetatable` | same, plus declaration sugar |
| every metamethod (`__index __newindex __call __concat __unm __add __sub __mul __div __idiv __mod __pow __len __eq __lt __le __iter __tostring __mode __metatable __name __namecall`) | same; type-declaration sugar for most, `static let __x` for the rest |
| `error`, `pcall`, `xpcall` | same, plus `throw`, `do`/`catch`, `try?` |
| coroutines | `coroutine` library, plus `async`/`await` |
| `require` by string, `./`, `../`, `@alias` | `import "path" as Name`, `require(path)` |
| `getfenv`, `setfenv` | not in the language. The host sets environments with `tk_getfenv` and `tk_setfenv` |
| experimental native classes (`class` behind a debug flag) | Tork `class` is table-based |
| class `deinit` (no Luau syntax; Luau has only the C API) | `deinit { }` |
| `export` values (flagged in 0.741) | `public` declarations |
| shebang line | `#!` first line |
| comment directives `--!strict --!nonstrict --!nocheck --!native --!optimize` | not in Tork: none |
| `--!nolint` | not in Tork: none; lint rules are set in `.torkrc` |
| attributes `@native @checked @deprecated` | not in Tork |

## 2. Type system (checker only, erased at runtime)

| Luau | Tork |
|---|---|
| primitive types | `Double Int String Bool Nil Vector Buffer Thread Userdata` |
| `any`, `unknown`, `never` | `Any`, `Unknown`, `Never` |
| optional `T?` | `T?` |
| union `A \| B`, intersection `A & B` | same |
| singleton (literal) types | same |
| array `{T}`, map `{[K]: V}` | `[T]`, `[K: V]` |
| table shape `{x: T}` | `{ x: T }` |
| `read` / `write` properties | `let` / `set` (and `var` for both) |
| function types, multiple returns | `(A) -> (R1, R2)` |
| generics, constraints | `<T>`, `<T: P>` |
| generic packs `T...` | `each T` |
| `typeof(expr)` | `typeof(expr)` |
| cast `::` | `as` |
| `type`, `export type` | `typealias`, `public typealias` |
| type functions | `type func` |
| `self` in methods, metatable-based OOP typing | `class` declarations |
| type checker (`Luau.Analysis`, `luau-analyze`) | optional Tork checker library and `tork check` |

## 3. Standard library

Tork's standard library uses 1-based positions. Names match Luau's except
where a row says otherwise.

| Library | Tork |
|---|---|
| base (`assert error freeze getmetatable ipairs isFrozen next pairs pcall print rawequal rawget rawlen rawset select setmetatable tonumber tostring type typeof xpcall _G _VERSION`, plus `Array(repeating:count:)`) | no `gcinfo`, `getfenv`, `setfenv`, `newproxy` or global `unpack` |
| `string` | same |
| `table`, including `foreach foreachi getn` | no `table` global. Every table has methods: `append appendContents contains copy count dropFirst dropLast firstIndex insert isEmpty joined remove removeAll removeFirst removeLast sort sorted unpack` |
| `math` | same |
| `bit32` | same |
| `integer` | same |
| `vector` | same |
| `buffer` | same |
| `coroutine` | same |
| `utf8` | same |
| `os` (`clock date difftime time`) | `clock`, `date`, `time`; subtract times instead of `difftime` |
| `debug` (`info traceback`) | same |
| `isinstance`, `classof` | not in Tork |
| `loadstring` (provided by Luau's CLI, not the VM) | provided by the `tork` CLI, and by any host that links the compiler |
| `task` (Roblox-style scheduler) | Tork addition |

## 4. Configuration and modules

| Luau | Tork |
|---|---|
| `.luaurc` | `.torkrc` |
| `.luau` / `.lua` source | `.tork` |
| `aliases` | `aliases` |
| `globals` | `globals` |
| `lint` settings, `lintErrors`, `typeErrors` | `lint` with `"off"`, `"warning"` and `"error"` per rule |
| `languageMode` | not in Tork |
| `Luau.Require` library (require-by-string resolution for hosts) | not yet in Tork: a require resolver library for hosts |
| build options `LUA_VECTOR_DOUBLE` (double vector components) and `LUA_VECTOR_SIZE=4` | not yet in Tork |

## 5. C API (lua.h, lualib.h)

Tork's C API has the same capabilities under `tk_` names, with 1-based stack
indices; `tork.h` and `tork_lib.h` document each function.

| Luau capability | Tork |
|---|---|
| states and threads: `newstate close newthread mainthread resetthread isthreadreset` | `tk_newstate tk_close tk_newthread tk_mainthread tk_resetthread tk_isthreadreset` |
| stack: `absindex gettop settop pushvalue remove insert replace checkstack rawcheckstack xmove xpush` | same names |
| type checks and conversions: `is* type typename equal rawequal lessthan to* tointeger64 tounsignedx topointer` | same names; `tk_tointegerx` is 64-bit |
| push functions, including `pushinteger64 pushunsigned pushvfstring pushthread` | same names; `tk_pushinteger` is 64-bit |
| string atoms: `tostringatom tolstringatom namecallatom`, `useratom` callback | `tk_tostringatom tk_tolstringatom tk_namecallatom`, `useratom` |
| tables: `gettable getfield rawget rawgeti rawgetfield rawgetptagged createtable setreadonly getreadonly setsafeenv settable setfield rawset rawseti rawsetfield rawsetptagged next rawiter cleartable clonetable` | same names (`tk_freeze` is `tk_setreadonly(L, idx, 1)`) |
| metatables and environments: `getmetatable setmetatable getfenv setfenv` | same names |
| calls: `call pcall cpcall callyieldable pcallyieldable` | same names |
| coroutines: `yield break resume resumeerror status isyieldable costatus getthreaddata setthreaddata` | same names |
| experimental finalizers: `hasfinalizers pushfinalizerfunction addfinalizer` | `tk_addfinalizer tk_hasfinalizers tk_runfinalizers`, used by `deinit` |
| GC and memory: `gc memorydump setmemcat totalbytes allocationrate getallocf setmemorycage` | `tk_gc tk_heapdump tk_setmemcat tk_totalbytes tk_allocationrate tk_getallocf tk_setmemorycage` |
| userdata: `newuserdatatagged newuserdatataggedwithmetatable newuserdatadtor setuserdatatag setuserdatadtor getuserdatadtor setuserdatametatable getuserdatametatable getuserdataname userdatatag lightuserdatatag setlightuserdataname getlightuserdataname touserdatatagged tolightuserdatatagged` | same names |
| userdata GC integration: `setuserdatamark setembeddergc weakref weakunref getweakref` | same names |
| userdata direct field access and direct namecall: `registeruserdatadirectaccess registeruserdatadirectfieldget userdatadirectfield_set*` | same names; the interpreter's field and method paths call these for userdata |
| buffers: `newbuffer tobuffer` | same names |
| references: `ref unref getref` | same names |
| errors and misc: `error concat clock objlen setpointerencodekey encodepointer` | same names; `tk_clock` reads the host's clock |
| functions: `clonefunction usesexport` | `tk_clonefunction tk_usesexport` |
| debugging: `stackdepth getinfo getargument getlocal setlocal getupvalue setupvalue singlestep breakpoint atbreakpoint debugtrace getcoverage callhook` | same names; `tk_debugtrace` pushes its string |
| `lua_Debug` fields, including `protoid bytecodeid userdata` (option `p`) | `tk_Debug` |
| callbacks: `interrupt panic userthread useratom debugbreak debugstep debuginterrupt debugprotectederror` | `tk_Callbacks` |
| callbacks: `onallocate onfree preresume postresume userfinalizer` | `tk_Callbacks`; `userfinalizer` gets the finalizer thread |
| lualib: `luaL_register getmetafield callmeta check*/opt* checktype checkany newmetatable checkudata checkudatatagged checkbuffer where checkoption tolstring newstate findtable typename traceback` | `tkL_*` with the same names |
| lualib string buffer: `buffinit buffinitsize prepbuffsize addlstring addvalue addvalueany pushresult pushresultsize` | `tkL_*` |
| lualib setup: `openlibs sandbox sandboxthread` | `tk_openlibs tk_sandbox tk_sandboxthread` |

## 6. Compiler, tools and native code

| Luau | Tork |
|---|---|
| `Luau.Compiler` with optimization levels and debug levels | `tork_compiler` (`tkc_compile` with `optimize` and `debuginfo` options) |
| compiler options: mutable globals list, vector constructor and type names, disabled builtins, library member constants | `tkc_Options` fields `mutableglobals vectorlib vectorctor vectortype builtins_off knownlibs libconstant` |
| compiler options for native code's type information: `typeInfoLevel userdataTypes libraryMemberTypeCb`, and the bytecode's type information and cold flag (`LPF_NATIVE_COLD`) | not in Tork: it has no native code |
| compiler option `vectorPrecision` | `tkc_Options` field `vectorprecision` (0: float vectors) |
| bytecode loading `luau_load` with environment | `tk_load` |
| `luau` REPL and runner, `loadstring` in the REPL | `tork` CLI |
| `luau-compile` (bytecode output, text and binary) | `tork build --bytecode`, `tork disasm` |
| `luau-analyze` | `tork check` |
| linter (`Luau.Analysis` lint rules) | `tork lint`, rules renamed |
| AST dump (`luau-ast`) | not yet in Tork: `tork ast` |
| coverage and profiler (`--coverage`, `--profile`) | not yet in Tork: `tork run --coverage`, `tork run --profile` |
| `luau-reduce` (test-case reducer) | not yet in Tork: `tork reduce` |
| native code generation (`Luau.CodeGen`, x64 and arm64), its host IR hooks, options and CLI (`luau --codegen`, `luau-compile` codegen modes) | not in Tork: it runs interpreted |
| language server (third-party luau-lsp) | `tork lsp` |
