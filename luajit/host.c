/* SPDX-License-Identifier: Apache-2.0. Copyright (c) 2026 Erick Jung. */
/*
** Measurement host for LuaJIT 2.1, speaking the exact JSON protocol of
** lua/host.c and luau/host.cpp:
**
**   luajit_host time    <file> <O>   run_ns, result
**   luajit_host mem     <file> <O>   heap_peak, alloc_total, heap_live, result
**   luajit_host gc      <file> <O>   null metrics (LuaJIT has no GC step hook)
**   luajit_host compile <file> <O>   compile_ns, compile_peak, bytecode_size, load_ns, load_bytes
**   luajit_host state                state_ns, state_bytes
**
** Note: On 64-bit platforms without GC64, LuaJIT requires its own internal
** allocator (luaL_newstate). We use luaL_newstate() unconditionally for
** portable arm64/x64 builds and report live heap via lua_gc(LUA_GCCOUNT/B)
** and peak RSS via getrusage(RUSAGE_SELF).
*/
#ifndef __APPLE__
#define _POSIX_C_SOURCE 200809L
#endif
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <time.h>

#include "lua.h"
#include "lauxlib.h"
#include "lualib.h"
#include "luajit.h"

#define REPEAT 100
#define LOAD_REPEAT 1000

static long long nowns(void)
{
    struct timespec ts;
#ifdef CLOCK_UPTIME_RAW
    clock_gettime(CLOCK_UPTIME_RAW, &ts);
#else
    clock_gettime(CLOCK_MONOTONIC, &ts);
#endif
    return (long long)ts.tv_sec * 1000000000LL + ts.tv_nsec;
}

static size_t peak_rss(void)
{
    struct rusage ru;
    if (getrusage(RUSAGE_SELF, &ru) != 0)
        return 0;
#ifdef __APPLE__
    return (size_t)ru.ru_maxrss;
#else
    return (size_t)ru.ru_maxrss * 1024u;
#endif
}

static size_t lua_heap_bytes(lua_State *L)
{
    int kb = lua_gc(L, LUA_GCCOUNT, 0);
    int b = lua_gc(L, LUA_GCCOUNTB, 0);
    return (size_t)kb * 1024u + (size_t)b;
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

static lua_State *newstate(void)
{
    lua_State *L = luaL_newstate();
    if (!L) {
        fprintf(stderr, "luaL_newstate failed\n");
        exit(1);
    }
    luaL_openlibs(L);
    /* LuaJIT 2.1 with LUAJIT_ENABLE_LUA52COMPAT exposes unpack; alias table.unpack / table.pack if absent. */
    lua_getglobal(L, "table");
    lua_getfield(L, -1, "unpack");
    if (lua_isnil(L, -1)) {
        lua_pop(L, 1);
        lua_getglobal(L, "unpack");
        lua_setfield(L, -2, "unpack");
    } else {
        lua_pop(L, 1);
    }
    lua_pop(L, 1);
    luaL_dostring(L, "if not table.pack then table.pack = function(...) return { n = select('#', ...), ... } end end");
    return L;
}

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
    if (luaL_loadbuffer(L, src, len, "=bench") != 0) {
        fprintf(stderr, "compile error: %s\n", lua_tostring(L, -1));
        exit(1);
    }
}

static Buf compile(const char *src, size_t len)
{
    lua_State *L = newstate();
    Buf b = {NULL, 0, 0};
    loadsource(L, src, len);
    lua_dump(L, bufwrite, &b);
    lua_close(L);
    return b;
}

static void loadbc(lua_State *L, const Buf *bc)
{
    if (luaL_loadbuffer(L, bc->p, bc->n, "=bench") != 0) {
        fprintf(stderr, "load error: %s\n", lua_tostring(L, -1));
        exit(1);
    }
}

static const char *run(lua_State *L, char *out, size_t cap)
{
    size_t len;
    const char *s;
    if (lua_pcall(L, 0, 1, 0) != 0) {
        fprintf(stderr, "run error: %s\n", lua_tostring(L, -1));
        exit(1);
    }
    lua_getglobal(L, "tostring");
    lua_pushvalue(L, -2);
    lua_call(L, 1, 1);
    s = lua_tolstring(L, -1, &len);
    snprintf(out, cap, "%.*s", (int)len, s ? s : "");
    lua_pop(L, 2);
    return out;
}

int main(int argc, char **argv)
{
    const char *mode;
    char *src, result[256];
    size_t len;
    Buf bc;
    lua_State *L;

    if (argc == 2 && strcmp(argv[1], "state") == 0) {
        long long t0 = nowns(), t1;
        size_t bytes;
        int i;
        for (i = 0; i < REPEAT; i++)
            lua_close(newstate());
        t1 = nowns();
        L = newstate();
        bytes = lua_heap_bytes(L);
        printf("{\"state_ns\":%lld,\"state_bytes\":%zu}\n", (t1 - t0) / REPEAT, bytes);
        lua_close(L);
        return 0;
    }

    if (argc != 4) {
        fprintf(stderr, "usage: luajit_host time|mem|gc|compile <file> <O> | state\n");
        return 2;
    }
    mode = argv[1];
    src = readfile(argv[2], &len);

    if (strcmp(mode, "compile") == 0) {
        long long t0, t1, t2, t3;
        size_t before, loadbytes;
        int i;
        bc = compile(src, len);
        t0 = nowns();
        L = newstate();
        for (i = 0; i < REPEAT; i++) {
            loadsource(L, src, len);
            lua_pop(L, 1);
        }
        t1 = nowns();
        lua_close(L);

        L = newstate();
        before = lua_heap_bytes(L);
        loadbc(L, &bc);
        loadbytes = lua_heap_bytes(L) > before ? lua_heap_bytes(L) - before : 0;
        lua_pop(L, 1);
        t2 = nowns();
        for (i = 0; i < LOAD_REPEAT; i++) {
            loadbc(L, &bc);
            lua_pop(L, 1);
        }
        t3 = nowns();
        printf("{\"compile_ns\":%lld,\"compile_peak\":null,\"bytecode_size\":%zu,\"load_ns\":%lld,\"load_bytes\":%zu}\n",
               (t1 - t0) / REPEAT, bc.n, (t3 - t2) / LOAD_REPEAT, loadbytes);
        lua_close(L);
        free(bc.p);
        free(src);
        return 0;
    }

    bc = compile(src, len);
    L = newstate();
    loadbc(L, &bc);

    if (strcmp(mode, "time") == 0) {
        long long t0 = nowns(), t1;
        run(L, result, sizeof result);
        t1 = nowns();
        printf("{\"run_ns\":%lld,\"result\":\"%s\"}\n", t1 - t0, result);
    } else if (strcmp(mode, "mem") == 0) {
        run(L, result, sizeof result);
        lua_gc(L, LUA_GCCOLLECT, 0);
        printf("{\"heap_peak\":%zu,\"alloc_total\":null,\"heap_live\":%zu,\"result\":\"%s\"}\n",
               peak_rss(), lua_heap_bytes(L), result);
    } else if (strcmp(mode, "gc") == 0) {
        run(L, result, sizeof result);
        printf("{\"gc_pause_max_ns\":null,\"gc_total_ns\":null,\"result\":\"%s\"}\n", result);
    } else {
        fprintf(stderr, "unknown mode %s\n", mode);
        return 2;
    }
    lua_close(L);
    free(bc.p);
    free(src);
    return 0;
}
