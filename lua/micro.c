/* SPDX-License-Identifier: Apache-2.0. Copyright (c) 2026 Erick Jung. */
/*
** Data-structure micro-benchmarks for Lua 5.5. Uses Lua's internal
** functions directly (userdata for allocation, luaS_newlstr, luaH_*), so no
** side pays C API overhead. The work is defined in ../micro.h and mirrored
** by luau/micro.cpp and tork/micro.c.
*/
#include "lua.h"
#include "lauxlib.h"
#include "lgc.h"
#include "lobject.h"
#include "lstate.h"
#include "lstring.h"
#include "ltable.h"

#include "../micro.h"

static lua_State *L;
static int first = 1;
static double check = 0;

static void out(const char *name, double v)
{
    printf("%s\"%s\": %.6g", first ? "{" : ", ", name, v);
    first = 0;
}

/* Lua passes a type tag as osize for a new block. */
static void *alloc(void *ud, void *ptr, size_t osize, size_t nsize)
{
    return micro_alloc(ud, ptr, ptr ? osize : 0, nsize);
}

static void fullgc(void)
{
    luaC_fullgc(L, 0);
}

/* A table anchored on the stack, so the collector keeps it. */
static Table *anchored(int narr)
{
    lua_createtable(L, narr, 0);
    return hvalue(s2v(L->top.p - 1));
}

static void setslot(Table *t, const TValue *k, TValue *v)
{
    luaH_set(L, t, k, v);
    luaC_barrierback(L, obj2gco(t), v);
}

static void benchalloc(void)
{
    Table *root = anchored(MICRO_ROOT);
    long long t0;
    int r, i;
    fullgc();
    micro_peak = micro_cur;
    t0 = micro_now();
    for (r = 0; r < MICRO_ROUNDS; r++) {
        for (i = 0; i < MICRO_PER; i++) {
            size_t s = micro_objsize();
            Udata *u = luaS_newudata(L, s - udatamemoffset(0), 0);
            if (micro_rnd() % 4 == 0) {
                TValue k, v;
                setivalue(&k, (lua_Integer)(micro_rnd() % MICRO_ROOT) + 1);
                setuvalue(L, &v, u);
                setslot(root, &k, &v);
            }
        }
        fullgc();
    }
    out("alloc_ns", (double)(micro_now() - t0) / (MICRO_ROUNDS * MICRO_PER));
    out("alloc_peak", (double)micro_peak);
    lua_pop(L, 1);
    fullgc();
}

static void benchstrings(const char *name, int count, size_t minlen, size_t span)
{
    char *text = (char *)malloc((size_t)count * (minlen + span));
    size_t *off = (size_t *)malloc((size_t)(count + 1) * sizeof(size_t));
    char nm[64];
    size_t before, after;
    long long t0, t1, t2;
    int i, h;
    off[0] = 0;
    for (i = 0; i < count; i++)
        off[i + 1] = off[i] + micro_mkstr(text + off[i], (uint32_t)i, minlen, span);

    fullgc();
    before = micro_cur;
    t0 = micro_now();
    for (i = 0; i < count; i++)
        luaS_newlstr(L, text + off[i], off[i + 1] - off[i]);
    t1 = micro_now();
    after = micro_cur;
    for (h = 0; h < MICRO_HITS; h++)
        for (i = 0; i < count; i++) {
            TString *s = luaS_newlstr(L, text + off[i], off[i + 1] - off[i]);
            check += (double)tsslen(s);
        }
    t2 = micro_now();

    snprintf(nm, sizeof nm, "str_%s_new_ns", name);
    out(nm, (double)(t1 - t0) / count);
    snprintf(nm, sizeof nm, "str_%s_hit_ns", name);
    out(nm, (double)(t2 - t1) / ((double)count * MICRO_HITS));
    snprintf(nm, sizeof nm, "str_%s_bytes", name);
    out(nm, (double)(after - before) / count);
    fullgc();
    free(text);
    free(off);
}

static TString *keys[MICRO_NKEYS];

static void key(TValue *k, int w, int j)
{
    if (w == 0) {
        setivalue(k, (lua_Integer)j + 1);
    } else if (w == 1) {
        setsvalue(L, k, keys[j]);
    } else if (MICRO_MIXKIND(j) == 0) {
        setivalue(k, (lua_Integer)MICRO_MIXNUM(j) + 1);
    } else if (MICRO_MIXKIND(j) == 1) {
        setsvalue(L, k, keys[j / 4]);
    } else {
        setfltvalue(k, MICRO_MIXFRAC(j));
    }
}

static void insert(Table *t, int w, int n)
{
    int j;
    for (j = 0; j < n; j++) {
        TValue k, v;
        key(&k, w, j);
        setfltvalue(&v, (lua_Number)j);
        setslot(t, &k, &v);
    }
}

static double get(Table *t, int w, int n)
{
    double s = 0;
    int j;
    for (j = 0; j < n; j++) {
        TValue k, v;
        key(&k, w, j);
        if (w == 0 || (w == 2 && MICRO_MIXKIND(j) == 0))
            luaH_getint(t, ivalue(&k), &v);
        else if (ttisstring(&k))
            luaH_getstr(t, tsvalue(&k), &v);
        else
            luaH_get(t, &k, &v);
        s += fltvalue(&v);
    }
    return s;
}

static void benchtables(void)
{
    static const char *names[] = {"arr", "str", "mix"};
    char buf[32], nm[64];
    Table *pool = anchored(MICRO_NKEYS);
    int i, w;
    for (i = 0; i < MICRO_NKEYS; i++) {
        TValue k, v;
        snprintf(buf, sizeof buf, "k%d", i);
        keys[i] = luaS_newlstr(L, buf, strlen(buf));
        setivalue(&k, i + 1);
        setsvalue(L, &v, keys[i]);
        setslot(pool, &k, &v);
    }
    for (w = 0; w < 3; w++) {
        long long ins = 0, gets = 0, nexts = 0, lens = 0;
        double ops = 0, bytes = 0;
        int si;
        for (si = 0; si < MICRO_NSIZES; si++) {
            int n = micro_sizes[si], reps = MICRO_TAB_ENTRIES / n, r;
            int base = lua_gettop(L);
            size_t before;
            long long t0, t1, t2, t3, t4;
            Table **ts = (Table **)malloc((size_t)reps * sizeof(Table *));
            lua_checkstack(L, reps + 8);
            fullgc();
            before = micro_cur;
            for (r = 0; r < reps; r++) {
                lua_createtable(L, 0, 0);  /* anchored on the stack */
                ts[r] = hvalue(s2v(L->top.p - 1));
            }
            t0 = micro_now();
            for (r = 0; r < reps; r++)
                insert(ts[r], w, n);
            t1 = micro_now();
            bytes += (double)(micro_cur - before);
            for (r = 0; r < reps; r++)
                check += get(ts[r], w, n);
            t2 = micro_now();
            for (r = 0; r < reps; r++) {
                StkId k = L->top.p;
                setnilvalue(s2v(k));
                while (luaH_next(L, ts[r], k))
                    check += fltvalue(s2v(k + 1));
            }
            t3 = micro_now();
            if (w == 0) {
                size_t total = 0;
                int j;
                for (r = 0; r < reps; r++)
                    for (j = 0; j < n; j++)
                        total += (size_t)luaH_getn(L, ts[r]);
                check += (double)total;
            }
            t4 = micro_now();
            ins += t1 - t0;
            gets += t2 - t1;
            nexts += t3 - t2;
            lens += t4 - t3;
            ops += (double)reps * n;
            free(ts);
            lua_settop(L, base);
        }
        snprintf(nm, sizeof nm, "tab_%s_insert_ns", names[w]);
        out(nm, ins / ops);
        snprintf(nm, sizeof nm, "tab_%s_get_ns", names[w]);
        out(nm, gets / ops);
        snprintf(nm, sizeof nm, "tab_%s_next_ns", names[w]);
        out(nm, nexts / ops);
        if (w == 0)
            out("tab_arr_len_ns", lens / ops);
        snprintf(nm, sizeof nm, "tab_%s_bytes", names[w]);
        out(nm, bytes / ops);
        fullgc();
    }
    lua_pop(L, 1);
}

int main(void)
{
    L = lua_newstate(alloc, NULL, luaL_makeseed(NULL));
    lua_checkstack(L, 8);
    benchalloc();
    benchstrings("short", MICRO_NSHORT, 8, 33);
    benchstrings("long", MICRO_NLONG, 100, 1900);
    benchtables();
    printf(", \"check\": %.17g}\n", check);
    lua_close(L);
    return 0;
}
