/* SPDX-License-Identifier: Apache-2.0. Copyright (c) 2026 Erick Jung. */
/*
** Data-structure micro-benchmarks for Tork. The work is
** defined in ../micro.h and mirrored by luau/micro.cpp; both call the
** runtimes' internal functions directly.
*/
#define _POSIX_C_SOURCE 200112L

#include "tk_gc.h"
#include "tk_mem.h"
#include "tk_string.h"
#include "tk_table.h"

#include "../micro.h"

static tk_State *L;
static int first = 1;
static double check = 0;

static void out(const char *name, double v)
{
    printf("%s\"%s\": %.6g", first ? "{" : ", ", name, v);
    first = 0;
}

/* A table anchored in the registry, so the collector keeps it. */
static tki_Table *anchored(const char *name, uint32_t narr)
{
    tki_Table *t = tki_newtable(L, narr, 0);
    tki_settab(tki_tsetstr(L, (tki_Table *)L->g->registry.u.obj, tki_newstr(L, name)), t);
    return t;
}

static void unanchor(const char *name)
{
    tki_setnil(tki_tsetstr(L, (tki_Table *)L->g->registry.u.obj, tki_newstr(L, name)));
}

static void benchalloc(void)
{
    tki_Table *root = anchored("root", MICRO_ROOT);
    long long t0;
    int r, i;
    tki_fullgc(L);
    micro_peak = micro_cur;
    t0 = micro_now();
    for (r = 0; r < MICRO_ROUNDS; r++) {
        for (i = 0; i < MICRO_PER; i++) {
            size_t s = micro_objsize();
            tki_Udata *u = tki_newudata(L, s - sizeof(tki_Udata), 0);
            if (micro_rnd() % 4 == 0) {
                int k = (int)(micro_rnd() % MICRO_ROOT);
                tki_setobj(tki_tsetnum(L, root, k + 1), u, TKI_TUSERDATA);
            }
        }
        tki_fullgc(L);
    }
    out("alloc_ns", (double)(micro_now() - t0) / (MICRO_ROUNDS * MICRO_PER));
    out("alloc_peak", (double)micro_peak);
    unanchor("root");
    tki_fullgc(L);
}

static void benchstrings(const char *name, int count, size_t minlen, size_t span)
{
    char *text = (char *)malloc(count * (minlen + span));
    size_t *off = (size_t *)malloc((count + 1) * sizeof(size_t));
    size_t before, after;
    long long t0, t1, t2;
    char nm[64];
    int i, h;
    off[0] = 0;
    for (i = 0; i < count; i++)
        off[i + 1] = off[i] + micro_mkstr(text + off[i], (uint32_t)i, minlen, span);

    tki_fullgc(L);
    before = micro_cur;
    t0 = micro_now();
    for (i = 0; i < count; i++)
        tki_newlstr(L, text + off[i], off[i + 1] - off[i]);
    t1 = micro_now();
    after = micro_cur;
    for (h = 0; h < MICRO_HITS; h++)
        for (i = 0; i < count; i++)
            check += tki_newlstr(L, text + off[i], off[i + 1] - off[i])->len;
    t2 = micro_now();

    snprintf(nm, sizeof nm, "str_%s_new_ns", name);
    out(nm, (double)(t1 - t0) / count);
    snprintf(nm, sizeof nm, "str_%s_hit_ns", name);
    out(nm, (double)(t2 - t1) / ((double)count * MICRO_HITS));
    snprintf(nm, sizeof nm, "str_%s_bytes", name);
    out(nm, (double)(after - before) / count);
    tki_fullgc(L);
    free(text);
    free(off);
}

static tki_String *keys[MICRO_NKEYS];

static void insert(tki_Table *t, int w, int n)
{
    int j;
    for (j = 0; j < n; j++) {
        tk_Value *slot;
        if (w == 0)
            slot = tki_tsetnum(L, t, j + 1);
        else if (w == 1)
            slot = tki_tsetstr(L, t, keys[j]);
        else if (MICRO_MIXKIND(j) == 0)
            slot = tki_tsetnum(L, t, MICRO_MIXNUM(j) + 1);
        else if (MICRO_MIXKIND(j) == 1)
            slot = tki_tsetstr(L, t, keys[j / 4]);
        else
            slot = tki_tsetnum(L, t, MICRO_MIXFRAC(j));
        tki_setnum(slot, j);
    }
}

static double get(const tki_Table *t, int w, int n)
{
    double s = 0;
    int j;
    for (j = 0; j < n; j++) {
        const tk_Value *v;
        if (w == 0)
            v = tki_tgetnum(t, j + 1);
        else if (w == 1)
            v = tki_tgetstr(t, keys[j]);
        else if (MICRO_MIXKIND(j) == 0)
            v = tki_tgetnum(t, MICRO_MIXNUM(j) + 1);
        else if (MICRO_MIXKIND(j) == 1)
            v = tki_tgetstr(t, keys[j / 4]);
        else
            v = tki_tgetnum(t, MICRO_MIXFRAC(j));
        s += v->u.num;
    }
    return s;
}

static void benchtables(void)
{
    static const char *names[] = {"arr", "str", "mix"};
    char buf[32], nm[64];
    tki_Table *pool = anchored("pool", MICRO_NKEYS);
    int i, w, si, r, j;
    for (i = 0; i < MICRO_NKEYS; i++) {
        snprintf(buf, sizeof buf, "k%d", i);
        keys[i] = tki_newlstr(L, buf, strlen(buf));
        tki_setstr(tki_tsetnum(L, pool, i + 1), keys[i]);
    }
    for (w = 0; w < 3; w++) {
        long long ins = 0, gets = 0, nexts = 0, lens = 0;
        double ops = 0, bytes = 0;
        for (si = 0; si < MICRO_NSIZES; si++) {
            int n = micro_sizes[si], reps = MICRO_TAB_ENTRIES / n;
            tki_Table **ts = (tki_Table **)malloc(reps * sizeof(tki_Table *));
            size_t before;
            long long t0, t1, t2, t3, t4;
            tki_fullgc(L);
            before = micro_cur;
            for (r = 0; r < reps; r++)
                ts[r] = tki_newtable(L, 0, 0);
            t0 = micro_now();
            for (r = 0; r < reps; r++)
                insert(ts[r], w, n);
            t1 = micro_now();
            bytes += (double)(micro_cur - before);
            for (r = 0; r < reps; r++)
                check += get(ts[r], w, n);
            t2 = micro_now();
            for (r = 0; r < reps; r++) {
                tk_Value k, v;
                tki_setnil(&k);
                while (tki_next(ts[r], &k, &v) == 1)
                    check += v.u.num;
            }
            t3 = micro_now();
            if (w == 0) {
                size_t total = 0;
                for (r = 0; r < reps; r++)
                    for (j = 0; j < n; j++)
                        total += tki_len(ts[r]);
                check += (double)total;
            }
            t4 = micro_now();
            ins += t1 - t0;
            gets += t2 - t1;
            nexts += t3 - t2;
            lens += t4 - t3;
            ops += (double)reps * n;
            free(ts);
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
        tki_fullgc(L);
    }
    unanchor("pool");
}

int main(void)
{
    L = tk_newstate(micro_alloc, NULL, NULL);
    benchalloc();
    benchstrings("short", MICRO_NSHORT, 8, 33);
    benchstrings("long", MICRO_NLONG, 100, 1900);
    benchtables();
    printf(", \"check\": %.17g}\n", check);
    tk_close(L);
    return 0;
}
