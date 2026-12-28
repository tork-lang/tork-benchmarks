/* SPDX-License-Identifier: Apache-2.0. Copyright (c) 2026 Erick Jung. */
/*
** Measurement host for Tork, with the protocol of
** luau/host.cpp: one process measures one run and prints one JSON
** line.
**
**   host time    <file> <O>   run_ns, result
**   host mem     <file> <O>   heap_peak, alloc_total, heap_live (after full GC), result
**   host gc      <file> <O>   gc_pause_max_ns, gc_total_ns, result
**   host compile <file> <O>   compile_ns, compile_peak, bytecode_size, load_ns, load_bytes
**   host state                state_ns, state_bytes
**   host roundtrip            roundtrip_ns: C calls a script function that
**                             calls a C function
**   host udfield              udfield_ns: a script reads two fields of a
**                             userdata through direct field getters
**                            , the faster optimization level
**
** <O> is the compiler's optimization level.
*/
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include "tork.h"
#include "tork_lib.h"
#include "tork_foundation.h"
#include "tork_math.h"
#include "tork_concurrency.h"
#include "tork_logging.h"

#define REPEAT 100
#define LOAD_REPEAT 1000

static long long nowns(void)
{
    struct timespec ts;
#ifdef CLOCK_UPTIME_RAW
    clock_gettime(CLOCK_UPTIME_RAW, &ts); /* nanoseconds on macOS, as steady_clock */
#else
    clock_gettime(CLOCK_MONOTONIC, &ts);
#endif
    return (long long)ts.tv_sec * 1000000000LL + ts.tv_nsec;
}

/* Counting allocator, for the heap and for the compiler. */
typedef struct Count {
    size_t cur, peak, total;
} Count;

static void *countalloc(void *ud, void *ptr, size_t osize, size_t nsize)
{
    Count *c = (Count *)ud;
    void *r;
    if (nsize == 0) {
        free(ptr);
        c->cur -= osize;
        return NULL;
    }
    r = realloc(ptr, nsize);
    if (r) {
        c->cur = c->cur - osize + nsize;
        if (nsize > osize)
            c->total += nsize - osize;
        if (c->cur > c->peak)
            c->peak = c->cur;
    }
    return r;
}

/* GC timing: the interrupt callback brackets each collection. */
static int instep;
static long long stepstart, pausemax, gctotal;

static void gcinterrupt(tk_State *L, int gc)
{
    long long t;
    (void)L;
    if (gc < 0)
        return;
    t = nowns();
    if (!instep) {
        stepstart = t;
    } else {
        long long d = t - stepstart;
        gctotal += d;
        if (d > pausemax)
            pausemax = d;
    }
    instep = !instep;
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
    if (fread(s, 1, (size_t)n, f) != (size_t)n)
        exit(1);
    s[n] = 0;
    fclose(f);
    *len = (size_t)n;
    return s;
}

static int level = 1;
static int sandboxed; /* the last argument was "sandbox" */

static char *compile(const char *src, size_t len, Count *c, size_t *size)
{
    tkc_Options opt;
    memset(&opt, 0, sizeof opt);
    opt.optimize = level;
    opt.debuginfo = 1;
    if (c) {
        opt.alloc = countalloc;
        opt.ud = c;
    }
    return tkc_compile(src, len, "=bench", &opt, size);
}

/* require for registered modules only: the json workload imports
   Foundation, and the geometry, channels and logging workloads their batteries. */
static int require(tk_State *L)
{
    const char *name = tkL_checkstring(L, 1);
    if (!tkL_findmodule(L, name))
        tkL_error(L, "no module named %s", name);
    return 1;
}

static tk_State *newstate(Count *c)
{
    tk_State *L = c ? tk_newstate(countalloc, c, NULL) : tk_newstate(NULL, NULL, NULL);
    tk_openlibs(L);
    return L;
}

/* A workload's state: the libraries, the batteries registered (each loads
   only when imported) and require. */
static tk_State *workstate(Count *c)
{
    tk_State *L = newstate(c);
    tork_open_math(L);
    tork_open_concurrency(L);
    tork_open_foundation(L);
    tork_open_logging(L);
    tk_pushcfunction(L, require, "require");
    tk_setglobal(L, "require");
    if (sandboxed)
        tk_sandbox(L);
    return L;
}

/* The script's own environment over the frozen globals, as tk_sandboxthread
   makes it. L keeps the globals themselves, because Concurrency looks them up
   without __index when it is first imported. */
static void pushenv(tk_State *L)
{
    tk_createtable(L, 0, 0);
    tk_createtable(L, 0, 1);
    tk_pushvalue(L, TK_GLOBALSINDEX);
    tk_setfield(L, -2, "__index");
    tk_freeze(L, -1);
    tk_setmetatable(L, -2);
    tk_setsafeenv(L, -1, 1);
}

static void load(tk_State *L, const char *bc, size_t size, int ownenv)
{
    if (ownenv)
        pushenv(L);
    else
        tk_pushvalue(L, TK_GLOBALSINDEX);
    if (tk_load(L, "=bench", bc, size, -1) != TK_OK) {
        fprintf(stderr, "load error: %s\n", tk_tostring(L, -1));
        exit(1);
    }
    tk_remove(L, -2);
}

/* Runs the loaded chunk; returns its result as text, in buf. */
static void run(tk_State *L, char *buf, size_t n)
{
    size_t len;
    const char *s;
    if (tk_pcall(L, 0, 1, TK_NOHANDLER) != TK_OK) {
        fprintf(stderr, "run error: %s\n", tk_tostring(L, -1));
        exit(1);
    }
    /* A workload with tasks returns a function giving its checksum once
       the scheduler has run every task (runtime.md §9.4). */
    while (tk_taskstep(L, 0, 0) > 0 && tk_tasknext(L) == 0)
        ;
    if (tk_isfunction(L, -1) && tk_pcall(L, 0, 1, TK_NOHANDLER) != TK_OK) {
        fprintf(stderr, "run error: %s\n", tk_tostring(L, -1));
        exit(1);
    }
    s = tkL_tolstring(L, -1, &len);
    snprintf(buf, n, "%.*s", (int)len, s);
    tk_pop(L, 2);
}

static int inc(tk_State *L)
{
    tk_pushnumber(L, tkL_checknumber(L, 1) + 1);
    return 1;
}

#define ROUNDTRIPS 2000000

static int roundtrip(void)
{
    tk_State *L = newstate(NULL);
    const char *src = "f = { x in inc(x) }";
    double sum = 0;
    long long t0, t1;
    int i;
    tk_pushcfunction(L, inc, "inc");
    tk_setglobal(L, "inc");
    if (tk_dostring(L, src) != TK_OK)
        return 1;
    tk_getglobal(L, "f");
    t0 = nowns();
    for (i = 0; i < ROUNDTRIPS; i++) {
        tk_pushvalue(L, -1);
        tk_pushnumber(L, i);
        tk_call(L, 1, 1);
        sum += tk_tonumber(L, -1);
        tk_pop(L, 1);
    }
    t1 = nowns();
    printf("{\"roundtrip_ns\":%.2f,\"result\":\"%.0f\"}\n", (double)(t1 - t0) / ROUNDTRIPS, sum);
    tk_close(L);
    return 0;
}

typedef struct Pt {
    double x, y;
} Pt;

static void ptx(void *ud, void *r) { tk_userdatadirectfield_setnumber(r, ((Pt *)ud)->x); }
static void pty(void *ud, void *r) { tk_userdatadirectfield_setnumber(r, ((Pt *)ud)->y); }

static int ptindex(tk_State *L)
{
    tk_pushnil(L);
    return 1;
}

#define UDFIELDS 20000000

static double udfield(int level, double *result)
{
    tk_State *L = newstate(NULL);
    const char *src = "f = { p, n in var s = 0\n for _ in 1...n { s += p.x + p.y }\n return s }";
    tkc_Options opt;
    size_t size;
    char *bc;
    long long t0, t1;
    Pt *p;
    tk_createtable(L, 0, 1);
    tk_pushcfunction(L, ptindex, "__index");
    tk_setfield(L, -2, "__index");
    tk_setuserdatametatable(L, 1);
    tk_registeruserdatadirectfieldget(L, 1, "x", ptx);
    tk_registeruserdatadirectfieldget(L, 1, "y", pty);
    memset(&opt, 0, sizeof opt);
    opt.optimize = level;
    bc = tkc_compile(src, strlen(src), "=bench", &opt, &size);
    if (tk_load(L, "=bench", bc, size, TK_GLOBALSINDEX) != TK_OK || tk_pcall(L, 0, 0, TK_NOHANDLER) != TK_OK) {
        fprintf(stderr, "udfield: %s\n", tk_tostring(L, -1));
        exit(1);
    }
    tkc_free(bc);
    tk_getglobal(L, "f");
    p = (Pt *)tk_newuserdatataggedwithmetatable(L, sizeof(Pt), 1);
    p->x = 1;
    p->y = 2;
    tk_pushnumber(L, UDFIELDS);
    t0 = nowns();
    tk_call(L, 2, 1);
    t1 = nowns();
    *result = tk_tonumber(L, -1);
    tk_close(L);
    return (double)(t1 - t0) / UDFIELDS;
}

int main(int argc, char **argv)
{
    const char *mode;
    char *src, *bc, result[256];
    size_t len, size = 0;
    tk_State *L;
    if (argc > 2 && strcmp(argv[argc - 1], "sandbox") == 0) {
        sandboxed = 1;
        argc--;
    }
    if (argc == 2 && strcmp(argv[1], "roundtrip") == 0)
        return roundtrip();
    if (argc == 2 && strcmp(argv[1], "udfield") == 0) {
        double r1, r2, t1 = udfield(1, &r1), t2 = udfield(2, &r2);
        printf("{\"udfield_ns\":%.3f,\"result\":\"%.0f\"}\n", t1 < t2 ? t1 : t2, r1);
        return 0;
    }
    if (argc == 2 && strcmp(argv[1], "state") == 0) {
        long long t0 = nowns(), t1;
        Count c = {0, 0, 0};
        int i;
        for (i = 0; i < REPEAT; i++)
            tk_close(newstate(NULL));
        t1 = nowns();
        L = newstate(&c);
        printf("{\"state_ns\":%lld,\"state_bytes\":%zu}\n", (t1 - t0) / REPEAT, c.cur);
        tk_close(L);
        return 0;
    }
    if (argc != 4) {
        fprintf(stderr, "usage: tork_host time|mem|gc|compile <file> <O> [sandbox] | state | roundtrip | udfield\n");
        return 2;
    }
    mode = argv[1];
    src = readfile(argv[2], &len);
    level = atoi(argv[3]);

    if (strcmp(mode, "compile") == 0) {
        Count cc = {0, 0, 0}, heap = {0, 0, 0};
        long long t0, t1, t2, t3;
        size_t before, loadbytes;
        int i;
        bc = compile(src, len, &cc, &size);
        if (bc[0] == 0) {
            fprintf(stderr, "compile error: %s\n", bc + 1);
            return 1;
        }
        tkc_free(bc);
        bc = NULL;
        t0 = nowns();
        for (i = 0; i < REPEAT; i++) {
            char *b = compile(src, len, NULL, &size);
            if (i == REPEAT - 1)
                bc = b;
            else
                tkc_free(b);
        }
        t1 = nowns();
        L = newstate(&heap);
        before = heap.cur;
        load(L, bc, size, 0);
        loadbytes = heap.cur - before;
        tk_pop(L, 1);
        t2 = nowns();
        for (i = 0; i < LOAD_REPEAT; i++) {
            load(L, bc, size, 0);
            tk_pop(L, 1);
        }
        t3 = nowns();
        printf("{\"compile_ns\":%lld,\"compile_peak\":%zu,\"bytecode_size\":%zu,\"load_ns\":%lld,\"load_bytes\":%zu}\n",
               (t1 - t0) / REPEAT, cc.peak, size, (t3 - t2) / LOAD_REPEAT, loadbytes);
        tk_close(L);
        tkc_free(bc);
        free(src);
        return 0;
    }

    bc = compile(src, len, NULL, &size);
    if (strcmp(mode, "time") == 0) {
        long long t0, t1;
        L = workstate(NULL);
        load(L, bc, size, sandboxed);
        t0 = nowns();
        run(L, result, sizeof result);
        t1 = nowns();
        printf("{\"run_ns\":%lld,\"result\":\"%s\"}\n", t1 - t0, result);
    } else if (strcmp(mode, "mem") == 0) {
        Count heap = {0, 0, 0};
        size_t base;
        L = workstate(&heap);
        load(L, bc, size, sandboxed);
        heap.peak = heap.cur;
        base = heap.total;
        run(L, result, sizeof result);
        tk_gc(L, TK_GC_COLLECT, 0);
        printf("{\"heap_peak\":%zu,\"alloc_total\":%zu,\"heap_live\":%zu,\"result\":\"%s\"}\n", heap.peak,
               heap.total - base, heap.cur, result);
        tk_close(L);
        L = NULL;
    } else if (strcmp(mode, "gc") == 0) {
        L = workstate(NULL);
        tk_callbacks(L)->interrupt = gcinterrupt;
        load(L, bc, size, sandboxed);
        run(L, result, sizeof result);
        printf("{\"gc_pause_max_ns\":%lld,\"gc_total_ns\":%lld,\"result\":\"%s\"}\n", pausemax, gctotal, result);
    } else {
        fprintf(stderr, "unknown mode %s\n", mode);
        return 2;
    }
    if (L)
        tk_close(L);
    tkc_free(bc);
    free(src);
    return 0;
}
