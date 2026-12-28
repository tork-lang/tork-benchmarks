/* SPDX-License-Identifier: Apache-2.0. Copyright (c) 2026 Erick Jung. */
/*
** Measurement host for Tork AOT-compiled workloads.
** Linked with one AOT-emitted module (`mod_000.c` exporting `tork_aot_mod_0_load`),
** libtork_aot.a, batteries, and libtork.a. Speaks the exact same JSON protocol as
** tork/host.c. With a last argument "sandbox" the module runs in a sandboxed
** state; the executables of `tork build --aot` do not:
**
**   aot_host time   -> {"run_ns": ..., "result": "..."}
**   aot_host mem    -> {"heap_peak": ..., "alloc_total": ..., "heap_live": ..., "result": "..."}
**   aot_host gc     -> {"gc_pause_max_ns": ..., "gc_total_ns": ..., "result": "..."}
**   aot_host state  -> {"state_ns": ..., "state_bytes": ...}
*/
#define _POSIX_C_SOURCE 200809L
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

extern int tork_aot_mod_0_load(tk_State *L, int env_idx);

#define REPEAT 100

static int sandboxed;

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

static tk_State *workstate(Count *c)
{
    tk_State *L = newstate(c);
    tork_open_math(L);
    tork_open_concurrency(L);
    tork_open_foundation(L);
    tork_open_logging(L);
    tk_pushcfunction(L, require, "require");
    tk_setglobal(L, "require");
    if (sandboxed) {
        tk_sandbox(L);
        tk_sandboxthread(L);
    }
    return L;
}

static void run(tk_State *L, char *buf, size_t n)
{
    size_t len;
    const char *s;
    if (tk_pcall(L, 0, 1, TK_NOHANDLER) != TK_OK) {
        fprintf(stderr, "run error: %s\n", tk_tostring(L, -1));
        exit(1);
    }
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

int main(int argc, char **argv)
{
    const char *mode;
    char result[256];
    tk_State *L = NULL;

    if (argc < 2) {
        fprintf(stderr, "usage: aot_host time|mem|gc|state [sandbox]\n");
        return 2;
    }
    mode = argv[1];
    sandboxed = argc > 2 && strcmp(argv[2], "sandbox") == 0;

    if (strcmp(mode, "state") == 0) {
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

    if (strcmp(mode, "time") == 0) {
        long long t0, t1;
        L = workstate(NULL);
        tork_aot_mod_0_load(L, TK_GLOBALSINDEX);
        t0 = nowns();
        run(L, result, sizeof result);
        t1 = nowns();
        printf("{\"run_ns\":%lld,\"result\":\"%s\"}\n", t1 - t0, result);
    } else if (strcmp(mode, "mem") == 0) {
        Count heap = {0, 0, 0};
        size_t base;
        L = workstate(&heap);
        tork_aot_mod_0_load(L, TK_GLOBALSINDEX);
        heap.peak = heap.cur;
        base = heap.total;
        run(L, result, sizeof result);
        tk_gc(L, TK_GC_COLLECT, 0);
        printf("{\"heap_peak\":%zu,\"alloc_total\":%zu,\"heap_live\":%zu,\"result\":\"%s\"}\n",
               heap.peak, heap.total - base, heap.cur, result);
        tk_close(L);
        L = NULL;
    } else if (strcmp(mode, "gc") == 0) {
        L = workstate(NULL);
        tk_callbacks(L)->interrupt = gcinterrupt;
        tork_aot_mod_0_load(L, TK_GLOBALSINDEX);
        run(L, result, sizeof result);
        printf("{\"gc_pause_max_ns\":%lld,\"gc_total_ns\":%lld,\"result\":\"%s\"}\n",
               pausemax, gctotal, result);
    } else {
        fprintf(stderr, "unknown mode %s\n", mode);
        return 2;
    }
    if (L)
        tk_close(L);
    return 0;
}
