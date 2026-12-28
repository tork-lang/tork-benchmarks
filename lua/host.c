/* SPDX-License-Identifier: Apache-2.0. Copyright (c) 2026 Erick Jung. */
/*
** Measurement host for Lua 5.5, with the protocol of luau/host.cpp: one
** process measures one run and prints one JSON line.
**
**   host time    <file> <O>   run_ns, result
**   host mem     <file> <O>   heap_peak, alloc_total, heap_live (after full GC), result
**   host gc      <file> <O>   null metrics: Lua has no hook around a GC step
**   host compile <file> <O>   compile_ns, compile_peak, bytecode_size, load_ns, load_bytes
**   host state                state_ns, state_bytes
**   host roundtrip            roundtrip_ns: C calls a script function that calls a C function
**   host udfield              udfield_ns: a script reads two fields of a userdata
**                             through its __index C function, Lua's way to bind one
**   host fileio <file> <dir>  runs the script, which times its own I/O through io
**                             with bench_clock, a monotonic clock
**
** Lua has one compiler level; <O> is accepted and ignored. Compiling is
** luaL_loadbuffer on the source; the bytecode is what lua_dump writes (with
** debug information, as the other hosts keep line information).
*/
#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include "lua.h"
#include "lauxlib.h"
#include "lualib.h"

#define REPEAT 100
#define LOAD_REPEAT 1000
#define ROUNDTRIPS 2000000
#define UDFIELDS 20000000

static long long nowns(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (long long)ts.tv_sec * 1000000000LL + ts.tv_nsec;
}

/* Counting allocator for the VM heap. */
static size_t heapcur, heappeak, heaptotal;

static void *countalloc(void *ud, void *ptr, size_t osize, size_t nsize)
{
    void *r;
    (void)ud;
    if (ptr == NULL)
        osize = 0;
    if (nsize == 0) {
        free(ptr);
        heapcur -= osize;
        return NULL;
    }
    r = realloc(ptr, nsize);
    if (r) {
        heapcur += nsize - osize;
        if (nsize > osize)
            heaptotal += nsize - osize;
        if (heapcur > heappeak)
            heappeak = heapcur;
    }
    return r;
}

static char *readfile(const char *path, size_t *len)
{
    FILE *f = fopen(path, "rb");
    char *s;
    long n;
    if (f == NULL) {
        fprintf(stderr, "cannot open %s\n", path);
        exit(1);
    }
    fseek(f, 0, SEEK_END);
    n = ftell(f);
    fseek(f, 0, SEEK_SET);
    s = (char *)malloc((size_t)n + 1);
    *len = fread(s, 1, (size_t)n, f);
    s[*len] = 0;
    fclose(f);
    return s;
}

static lua_State *newstate(int counting)
{
    lua_State *L = counting ? lua_newstate(countalloc, NULL, luaL_makeseed(NULL)) : luaL_newstate();
    luaL_openlibs(L);
    lua_gc(L, LUA_GCGEN); /* as the lua command runs scripts */
    return L;
}

/* Bytecode of a source chunk: compiled, then dumped. */
typedef struct Buf {
    char *p;
    size_t n, cap;
} Buf;

static int bufwrite(lua_State *L, const void *p, size_t sz, void *ud)
{
    Buf *b = (Buf *)ud;
    (void)L;
    if (b->n + sz > b->cap) {
        b->cap = (b->n + sz) * 2;
        b->p = (char *)realloc(b->p, b->cap);
    }
    memcpy(b->p + b->n, p, sz);
    b->n += sz;
    return 0;
}

static void loadsource(lua_State *L, const char *src, size_t len)
{
    if (luaL_loadbuffer(L, src, len, "=bench") != LUA_OK) {
        fprintf(stderr, "compile error: %s\n", lua_tostring(L, -1));
        exit(1);
    }
}

static Buf compile(const char *src, size_t len)
{
    lua_State *L = luaL_newstate();
    Buf b = {NULL, 0, 0};
    loadsource(L, src, len);
    lua_dump(L, bufwrite, &b, 0);
    lua_close(L);
    return b;
}

static void loadbc(lua_State *L, const Buf *bc)
{
    if (luaL_loadbufferx(L, bc->p, bc->n, "=bench", "b") != LUA_OK) {
        fprintf(stderr, "load error: %s\n", lua_tostring(L, -1));
        exit(1);
    }
}

static const char *run(lua_State *L, char *out, size_t cap)
{
    size_t len;
    const char *s;
    if (lua_pcall(L, 0, 1, 0) != LUA_OK) {
        fprintf(stderr, "run error: %s\n", lua_tostring(L, -1));
        exit(1);
    }
    s = luaL_tolstring(L, -1, &len);
    snprintf(out, cap, "%.*s", (int)len, s);
    lua_pop(L, 2);
    return out;
}

/* bench_clock(): monotonic seconds, for fileio.lua. */
static int benchclock(lua_State *L)
{
    lua_pushnumber(L, (double)nowns() / 1e9);
    return 1;
}

static int inc(lua_State *L)
{
    lua_pushnumber(L, luaL_checknumber(L, 1) + 1);
    return 1;
}

typedef struct Pt {
    double x, y;
} Pt;

static int ptindex(lua_State *L)
{
    Pt *p = (Pt *)lua_touserdata(L, 1);
    const char *k = lua_tostring(L, 2);
    if (k && k[0] == 'x' && k[1] == 0)
        lua_pushnumber(L, p->x);
    else if (k && k[0] == 'y' && k[1] == 0)
        lua_pushnumber(L, p->y);
    else
        lua_pushnil(L);
    return 1;
}

int main(int argc, char **argv)
{
    char res[256];
    if (argc == 4 && strcmp(argv[1], "fileio") == 0) {
        size_t len;
        char *src = readfile(argv[2], &len);
        lua_State *L = newstate(0);
        lua_register(L, "bench_clock", benchclock);
        loadsource(L, src, len);
        lua_pushstring(L, argv[3]);
        if (lua_pcall(L, 1, 0, 0) != LUA_OK) {
            fprintf(stderr, "fileio: %s\n", lua_tostring(L, -1));
            return 1;
        }
        lua_close(L);
        free(src);
        return 0;
    }
    if (argc == 2 && strcmp(argv[1], "udfield") == 0) {
        static const char src[] = "f = function(p, n) local s = 0 for i = 1, n do s = s + p.x + p.y end return s end";
        lua_State *L = newstate(0);
        Pt *p;
        long long t0, t1;
        double r;
        luaL_newmetatable(L, "Pt");
        lua_pushcfunction(L, ptindex);
        lua_setfield(L, -2, "__index");
        lua_pop(L, 1);
        loadsource(L, src, sizeof src - 1);
        lua_call(L, 0, 0);
        lua_getglobal(L, "f");
        p = (Pt *)lua_newuserdatauv(L, sizeof(Pt), 0);
        p->x = 1;
        p->y = 2;
        luaL_setmetatable(L, "Pt");
        lua_pushnumber(L, UDFIELDS);
        t0 = nowns();
        lua_call(L, 2, 1);
        t1 = nowns();
        r = lua_tonumber(L, -1);
        printf("{\"udfield_ns\":%.3f,\"result\":\"%.0f\"}\n", (double)(t1 - t0) / UDFIELDS, r);
        lua_close(L);
        return 0;
    }
    if (argc == 2 && strcmp(argv[1], "roundtrip") == 0) {
        static const char src[] = "f = function(x) return inc(x) end";
        lua_State *L = newstate(0);
        double sum = 0;
        long long t0, t1;
        int i;
        lua_register(L, "inc", inc);
        loadsource(L, src, sizeof src - 1);
        lua_call(L, 0, 0);
        lua_getglobal(L, "f");
        t0 = nowns();
        for (i = 0; i < ROUNDTRIPS; i++) {
            lua_pushvalue(L, -1);
            lua_pushnumber(L, i);
            lua_call(L, 1, 1);
            sum += lua_tonumber(L, -1);
            lua_pop(L, 1);
        }
        t1 = nowns();
        printf("{\"roundtrip_ns\":%.2f,\"result\":\"%.0f\"}\n", (double)(t1 - t0) / ROUNDTRIPS, sum);
        lua_close(L);
        return 0;
    }
    if (argc == 2 && strcmp(argv[1], "state") == 0) {
        long long t0 = nowns(), t1;
        lua_State *L;
        int i;
        for (i = 0; i < REPEAT; i++)
            lua_close(newstate(0));
        t1 = nowns();
        L = newstate(1);
        printf("{\"state_ns\":%lld,\"state_bytes\":%zu}\n", (t1 - t0) / REPEAT, heapcur);
        lua_close(L);
        return 0;
    }
    if (argc != 4 && argc != 5) {
        fprintf(stderr, "usage: lua_host time|mem|gc|compile <file> <O> | state | roundtrip | udfield | fileio <file> <dir>\n");
        return 2;
    }
    {
        const char *mode = argv[1];
        size_t len;
        char *src = readfile(argv[2], &len);
        Buf bc;
        lua_State *L;

        if (strcmp(mode, "compile") == 0) {
            long long t0, t1, t2, t3;
            size_t base, peak, before, loadbytes;
            int i;
            /* Compiler peak: heap held while the source compiles, beyond the state's own. */
            L = newstate(1);
            base = heapcur;
            heappeak = heapcur;
            loadsource(L, src, len);
            peak = heappeak - base;
            lua_close(L);
            bc = compile(src, len);
            L = newstate(0);
            t0 = nowns();
            for (i = 0; i < REPEAT; i++) {
                loadsource(L, src, len);
                lua_pop(L, 1);
            }
            t1 = nowns();
            lua_close(L);
            L = newstate(1);
            before = heapcur;
            loadbc(L, &bc);
            loadbytes = heapcur - before;
            lua_pop(L, 1);
            t2 = nowns();
            for (i = 0; i < LOAD_REPEAT; i++) {
                loadbc(L, &bc);
                lua_pop(L, 1);
            }
            t3 = nowns();
            printf("{\"compile_ns\":%lld,\"compile_peak\":%zu,\"bytecode_size\":%zu,\"load_ns\":%lld,\"load_bytes\":%zu}\n",
                   (t1 - t0) / REPEAT, peak, bc.n, (t3 - t2) / LOAD_REPEAT, loadbytes);
            lua_close(L);
            return 0;
        }

        bc = compile(src, len);
        if (strcmp(mode, "gc") == 0) {
            /* No per-step hook: run for the result only, report no figures. */
            L = newstate(0);
            loadbc(L, &bc);
            printf("{\"gc_pause_max_ns\":null,\"gc_total_ns\":null,\"result\":\"%s\"}\n", run(L, res, sizeof res));
            lua_close(L);
            return 0;
        }
        L = newstate(strcmp(mode, "mem") == 0);
        loadbc(L, &bc);
        if (strcmp(mode, "time") == 0) {
            long long t0 = nowns(), t1;
            run(L, res, sizeof res);
            t1 = nowns();
            printf("{\"run_ns\":%lld,\"result\":\"%s\"}\n", t1 - t0, res);
        } else if (strcmp(mode, "mem") == 0) {
            size_t base;
            heappeak = heapcur;
            base = heaptotal;
            run(L, res, sizeof res);
            lua_gc(L, LUA_GCCOLLECT, 0);
            printf("{\"heap_peak\":%zu,\"alloc_total\":%zu,\"heap_live\":%zu,\"result\":\"%s\"}\n",
                   heappeak, heaptotal - base, heapcur, res);
        } else {
            fprintf(stderr, "unknown mode %s\n", mode);
            return 2;
        }
        lua_close(L);
        free(src);
        free(bc.p);
    }
    return 0;
}
