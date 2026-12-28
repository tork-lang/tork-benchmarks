// Measurement host for the Luau reference. One process measures one run and
// prints one JSON line. The Tork and Lua hosts implement the same protocol:
//
//   host time    <file> <O>   run_ns, result
//   host mem     <file> <O>   heap_peak, alloc_total, heap_live (after full GC), result
//   host gc      <file> <O>   gc_pause_max_ns, gc_total_ns, result
//   host compile <file> <O>   compile_ns, compile_peak, bytecode_size, load_ns, load_bytes
//   host state                state_ns, state_bytes
//   host roundtrip            roundtrip_ns: C calls a script function that
//                             calls a C function
//   host udfield              udfield_ns: a script reads two fields of a
//                             userdata through direct field getters
//                            , the faster optimization level
//   host fileio <file> <dir>  fileio_ns: the script's file I/O through File,
//                             a C binding equivalent to Tork's System
//                             FileHandle, at level 2
//
// Compile, load and state times are means over many iterations in one
// process, so microsecond-scale steps are measured above timer noise.
// Compile and load are never part of run_ns. Modes are separate processes so
// that instrumentation (counting allocator, GC hooks) never slows run_ns.

#include "Luau/Common.h"
#include "Luau/ExperimentalFlags.h"
#include "lua.h"
#include "lualib.h"
#include "luacode.h"
#ifdef LUAU_BENCH_NATIVE
#include "Luau/CodeGen.h"
#endif

#include <cerrno>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <new>
#include <string>

static const int REPEAT = 100;
static const int LOAD_REPEAT = 1000;

static long long nowNs()
{
    return std::chrono::duration_cast<std::chrono::nanoseconds>(
               std::chrono::steady_clock::now().time_since_epoch())
        .count();
}

// Counting for operator new, used only while the compiler runs.
static bool countNew = false;
static size_t newCur = 0, newPeak = 0;

void* operator new(size_t size)
{
    size_t* p = (size_t*)malloc(size + sizeof(size_t) * 2);
    if (!p)
        throw std::bad_alloc();
    p[0] = countNew ? size : 0;
    if (countNew)
    {
        newCur += size;
        if (newCur > newPeak)
            newPeak = newCur;
    }
    return p + 2;
}

void operator delete(void* ptr) noexcept
{
    if (!ptr)
        return;
    size_t* p = (size_t*)ptr - 2;
    newCur -= p[0];
    free(p);
}

void operator delete(void* ptr, size_t) noexcept
{
    operator delete(ptr);
}

// Counting allocator for the VM heap.
static size_t heapCur = 0, heapPeak = 0, heapTotal = 0;

static void* countingAlloc(void*, void* ptr, size_t osize, size_t nsize)
{
    if (nsize == 0)
    {
        free(ptr);
        heapCur -= osize;
        return nullptr;
    }
    void* r = realloc(ptr, nsize);
    if (r)
    {
        heapCur += nsize - osize;
        if (nsize > osize)
            heapTotal += nsize - osize;
        if (heapCur > heapPeak)
            heapPeak = heapCur;
    }
    return r;
}

// GC step timing: Luau calls interrupt with gc >= 0 before and after each step.
static bool inStep = false;
static long long stepStart = 0, pauseMax = 0, gcTotal = 0;

static void gcInterrupt(lua_State*, int gc)
{
    if (gc < 0)
        return;
    long long t = nowNs();
    if (!inStep)
        stepStart = t;
    else
    {
        long long d = t - stepStart;
        gcTotal += d;
        if (d > pauseMax)
            pauseMax = d;
    }
    inStep = !inStep;
}

static std::string readFile(const char* path)
{
    FILE* f = fopen(path, "rb");
    if (!f)
    {
        fprintf(stderr, "cannot open %s\n", path);
        exit(1);
    }
    std::string s;
    char buf[65536];
    size_t n;
    while ((n = fread(buf, 1, sizeof(buf), f)) > 0)
        s.append(buf, n);
    fclose(f);
    return s;
}

static std::string compile(const std::string& source, int level, size_t* outsize)
{
    lua_CompileOptions opts = {};
    opts.optimizationLevel = level;
    opts.debugLevel = 1;
#ifdef LUAU_BENCH_NATIVE
    opts.typeInfoLevel = 1; // annotations reach the native code generator
#endif
    char* bc = luau_compile(source.data(), source.size(), &opts, outsize);
    std::string r(bc, *outsize);
    free(bc);
    return r;
}

static lua_State* newState(bool counting)
{
    lua_State* L = counting ? lua_newstate(countingAlloc, nullptr) : luaL_newstate();
    luaL_openlibs(L);
#ifdef LUAU_BENCH_NATIVE
    if (Luau::CodeGen::isSupported())
        Luau::CodeGen::create(L);
#endif
    return L;
}

static void load(lua_State* L, const std::string& bc)
{
    if (luau_load(L, "=bench", bc.data(), bc.size(), 0) != 0)
    {
        fprintf(stderr, "load error: %s\n", lua_tostring(L, -1));
        exit(1);
    }
#ifdef LUAU_BENCH_NATIVE
    if (Luau::CodeGen::isSupported())
        Luau::CodeGen::compile(L, -1, 0);
#endif
}

static std::string run(lua_State* L)
{
    // In a coroutine, as the luau command runs scripts: with its flags pcall
    // costs less there than on the main thread.
    lua_State* T = lua_newthread(L);
    lua_pushvalue(L, -2);
    lua_xmove(L, T, 1);
    if (lua_resume(T, nullptr, 0) != 0)
    {
        fprintf(stderr, "run error: %s\n", lua_tostring(T, -1));
        exit(1);
    }
    lua_xmove(T, L, 1);
    size_t len;
    const char* s = luaL_tolstring(L, -1, &len);
    std::string r(s, len);
    lua_pop(L, 4); // the text, the result, the thread and the function
    return r;
}

static int inc(lua_State* L)
{
    lua_pushnumber(L, luaL_checknumber(L, 1) + 1);
    return 1;
}

static const int ROUNDTRIPS = 2000000;

struct Pt
{
    double x, y;
};

static void ptx(void* ud, void* r)
{
    lua_userdatadirectfield_setnumber(r, static_cast<Pt*>(ud)->x);
}

static void pty(void* ud, void* r)
{
    lua_userdatadirectfield_setnumber(r, static_cast<Pt*>(ud)->y);
}

static int ptindex(lua_State* L)
{
    lua_pushnil(L);
    return 1;
}

static const int UDFIELDS = 20000000;

static double udfield(int level, double* result)
{
    lua_State* L = newState(false);
    lua_createtable(L, 0, 1);
    lua_pushcfunction(L, ptindex, "__index");
    lua_setfield(L, -2, "__index");
    lua_setuserdatametatable(L, 1);
    lua_registeruserdatadirectfieldget(L, 1, "x", ptx);
    lua_registeruserdatadirectfieldget(L, 1, "y", pty);
    size_t size;
    std::string bc = compile("f = function(p, n) local s = 0 for i = 1, n do s += p.x + p.y end return s end", level, &size);
    load(L, bc);
    lua_call(L, 0, 0);
    lua_getglobal(L, "f");
    Pt* p = static_cast<Pt*>(lua_newuserdatataggedwithmetatable(L, sizeof(Pt), 1));
    p->x = 1;
    p->y = 2;
    lua_pushnumber(L, UDFIELDS);
    long long t0 = nowNs();
    lua_call(L, 2, 1);
    long long t1 = nowNs();
    *result = lua_tonumber(L, -1);
    lua_close(L);
    return double(t1 - t0) / UDFIELDS;
}

// File: open(path, mode) gives a handle over a FILE with write, read(n),
// readLine and close, as System's FileHandle does; remove(path).
struct FileBox
{
    FILE* f;
};

static FILE* checkFile(lua_State* L)
{
    FileBox* b = (FileBox*)luaL_checkudata(L, 1, "File");
    if (!b->f)
        luaL_error(L, "closed file");
    return b->f;
}

static int fileOpen(lua_State* L)
{
    const char* path = luaL_checkstring(L, 1);
    const char* mode = luaL_checkstring(L, 2);
    char m[4];
    snprintf(m, sizeof m, "%sb", mode);
    FILE* f = fopen(path, m);
    if (!f)
        luaL_error(L, "%s: %s", strerror(errno), path);
    FileBox* b = (FileBox*)lua_newuserdatadtor(L, sizeof(FileBox), [](lua_State*, void* p) {
        FileBox* b = (FileBox*)p;
        if (b->f)
            fclose(b->f);
    });
    b->f = f;
    luaL_getmetatable(L, "File");
    lua_setmetatable(L, -2);
    return 1;
}

static int fileWrite(lua_State* L)
{
    FILE* f = checkFile(L);
    size_t len;
    const char* s = luaL_checklstring(L, 2, &len);
    if (fwrite(s, 1, len, f) != len)
        luaL_error(L, "%s", strerror(errno));
    return 0;
}

static int fileRead(lua_State* L)
{
    FILE* f = checkFile(L);
    size_t want = (size_t)luaL_checknumber(L, 2);
    luaL_Strbuf b;
    char* p = luaL_buffinitsize(L, &b, want);
    size_t got = fread(p, 1, want, f);
    if (got == 0 && want > 0)
    {
        lua_pushnil(L);
        return 1;
    }
    luaL_pushresultsize(&b, got);
    return 1;
}

static int fileReadLine(lua_State* L)
{
    FILE* f = checkFile(L);
    luaL_Strbuf b;
    bool any = false;
    luaL_buffinit(L, &b);
    for (;;)
    {
        char* p = luaL_prepbuffsize(&b, 256);
        if (fgets(p, 256, f) == nullptr)
            break;
        any = true;
        size_t len = strlen(p);
        b.p += len;
        if (len > 0 && p[len - 1] == '\n')
        {
            b.p--;
            break;
        }
    }
    luaL_pushresult(&b);
    if (!any)
        lua_pushnil(L);
    return 1;
}

static int fileClose(lua_State* L)
{
    FileBox* b = (FileBox*)luaL_checkudata(L, 1, "File");
    if (b->f)
        fclose(b->f);
    b->f = nullptr;
    return 0;
}

static int fileRemove(lua_State* L)
{
    remove(luaL_checkstring(L, 1));
    return 0;
}

static void openFile(lua_State* L)
{
    luaL_newmetatable(L, "File");
    lua_newtable(L);
    lua_pushcfunction(L, fileWrite, "write");
    lua_setfield(L, -2, "write");
    lua_pushcfunction(L, fileRead, "read");
    lua_setfield(L, -2, "read");
    lua_pushcfunction(L, fileReadLine, "readLine");
    lua_setfield(L, -2, "readLine");
    lua_pushcfunction(L, fileClose, "close");
    lua_setfield(L, -2, "close");
    lua_setfield(L, -2, "__index");
    lua_pop(L, 1);
    lua_newtable(L);
    lua_pushcfunction(L, fileOpen, "open");
    lua_setfield(L, -2, "open");
    lua_pushcfunction(L, fileRemove, "remove");
    lua_setfield(L, -2, "remove");
    lua_setglobal(L, "File");
}

// The feature flags the luau command turns on (setLuauFlagsDefault in its
// CLI/src/Flags.cpp). They change some times in both directions.
static void setFlags()
{
    for (Luau::FValue<bool>* flag = Luau::FValue<bool>::list; flag; flag = flag->next)
        if (strncmp(flag->name, "Luau", 4) == 0 && !Luau::isAnalysisFlagExperimental(flag->name))
            flag->value = true;
}

int main(int argc, char** argv)
{
    setFlags();
    bool sandboxed = argc > 2 && strcmp(argv[argc - 1], "sandbox") == 0;
    if (sandboxed)
        argc--;
    if (argc == 4 && strcmp(argv[1], "fileio") == 0)
    {
        lua_State* L = newState(false);
        openFile(L);
        size_t size;
        std::string bc = compile(readFile(argv[2]), 2, &size);
        load(L, bc);
        lua_pushstring(L, argv[3]);
        if (lua_pcall(L, 1, 0, 0) != 0)
        {
            fprintf(stderr, "fileio: %s\n", lua_tostring(L, -1));
            return 1;
        }
        lua_close(L);
        return 0;
    }
    if (argc == 2 && strcmp(argv[1], "udfield") == 0)
    {
        double r1, r2, t1 = udfield(1, &r1), t2 = udfield(2, &r2);
        printf("{\"udfield_ns\":%.3f,\"result\":\"%.0f\"}\n", t1 < t2 ? t1 : t2, r1);
        return 0;
    }
    if (argc == 2 && strcmp(argv[1], "roundtrip") == 0)
    {
        lua_State* L = newState(false);
        lua_pushcfunction(L, inc, "inc");
        lua_setglobal(L, "inc");
        size_t size;
        std::string bc = compile("f = function(x) return inc(x) end", 1, &size);
        load(L, bc);
        lua_call(L, 0, 0);
        lua_getglobal(L, "f");
        double sum = 0;
        long long t0 = nowNs();
        for (int i = 0; i < ROUNDTRIPS; i++)
        {
            lua_pushvalue(L, -1);
            lua_pushnumber(L, i);
            lua_call(L, 1, 1);
            sum += lua_tonumber(L, -1);
            lua_pop(L, 1);
        }
        long long t1 = nowNs();
        printf("{\"roundtrip_ns\":%.2f,\"result\":\"%.0f\"}\n", double(t1 - t0) / ROUNDTRIPS, sum);
        lua_close(L);
        return 0;
    }
    if (argc == 2 && strcmp(argv[1], "state") == 0)
    {
        long long t0 = nowNs();
        for (int i = 0; i < REPEAT; i++)
            lua_close(newState(false));
        long long t1 = nowNs();
        lua_State* L = newState(true);
        printf("{\"state_ns\":%lld,\"state_bytes\":%zu}\n", (t1 - t0) / REPEAT, heapCur);
        lua_close(L);
        return 0;
    }
    if (argc != 4)
    {
        fprintf(stderr, "usage: luau_host time|mem|gc|compile <file> <O> [sandbox] | state\n");
        return 2;
    }
    const char* mode = argv[1];
    std::string source = readFile(argv[2]);
    int level = atoi(argv[3]);
    size_t size = 0;

    if (strcmp(mode, "compile") == 0)
    {
        countNew = true;
        std::string bc = compile(source, level, &size);
        countNew = false;
        long long t0 = nowNs();
        for (int i = 0; i < REPEAT; i++)
            compile(source, level, &size);
        long long t1 = nowNs();

        lua_State* L = newState(true);
        size_t before = heapCur;
        load(L, bc);
        size_t loadBytes = heapCur - before;
        lua_pop(L, 1);
        long long t2 = nowNs();
        for (int i = 0; i < LOAD_REPEAT; i++)
        {
            load(L, bc);
            lua_pop(L, 1);
        }
        long long t3 = nowNs();
        printf("{\"compile_ns\":%lld,\"compile_peak\":%zu,\"bytecode_size\":%zu,\"load_ns\":%lld,\"load_bytes\":%zu}\n",
            (t1 - t0) / REPEAT, newPeak, size, (t3 - t2) / LOAD_REPEAT, loadBytes);
        lua_close(L);
        return 0;
    }

    std::string bc = compile(source, level, &size);
    bool counting = strcmp(mode, "mem") == 0;
    lua_State* L = newState(counting);
    // As the luau command runs scripts: without a safe environment the fast
    // builtins and import caching are off. tork/host.c has the same option.
    if (sandboxed)
    {
        luaL_sandbox(L);
        luaL_sandboxthread(L);
    }
    load(L, bc);

    if (strcmp(mode, "time") == 0)
    {
        long long t0 = nowNs();
        std::string r = run(L);
        long long t1 = nowNs();
        printf("{\"run_ns\":%lld,\"result\":\"%s\"}\n", t1 - t0, r.c_str());
    }
    else if (counting)
    {
        heapPeak = heapCur;
        size_t base = heapTotal;
        std::string r = run(L);
        lua_gc(L, LUA_GCCOLLECT, 0);
        printf("{\"heap_peak\":%zu,\"alloc_total\":%zu,\"heap_live\":%zu,\"result\":\"%s\"}\n",
            heapPeak, heapTotal - base, heapCur, r.c_str());
    }
    else if (strcmp(mode, "gc") == 0)
    {
        lua_callbacks(L)->interrupt = gcInterrupt;
        std::string r = run(L);
        printf("{\"gc_pause_max_ns\":%lld,\"gc_total_ns\":%lld,\"result\":\"%s\"}\n", pauseMax, gcTotal, r.c_str());
    }
    else
    {
        fprintf(stderr, "unknown mode %s\n", mode);
        return 2;
    }
    lua_close(L);
    return 0;
}
