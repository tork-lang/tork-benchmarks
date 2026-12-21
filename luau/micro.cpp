// Data-structure micro-benchmarks for the Luau reference.
// Uses Luau's internal functions directly (allocator through userdata,
// luaS_newlstr, luaH_*), so neither side pays C API overhead. The work is
// defined in ../micro.h and mirrored by tork/micro.c.

#include "lua.h"
#include "lgc.h"
#include "lobject.h"
#include "lstate.h"
#include "lstring.h"
#include "ltable.h"
#include "ludata.h"

#include "../micro.h"

static lua_State* L;
static int first = 1;
static double check = 0;

static void out(const char* name, double v)
{
    printf("%s\"%s\": %.6g", first ? "{" : ", ", name, v);
    first = 0;
}

// A table anchored on the stack, so the collector keeps it.
static LuaTable* anchored(int narr)
{
    lua_createtable(L, narr, 0);
    return hvalue(L->top - 1);
}

static void benchalloc()
{
    LuaTable* root = anchored(MICRO_ROOT);
    long long t0;
    luaC_fullgc(L);
    micro_peak = micro_cur;
    t0 = micro_now();
    for (int r = 0; r < MICRO_ROUNDS; r++)
    {
        for (int i = 0; i < MICRO_PER; i++)
        {
            size_t s = micro_objsize();
            Udata* u = luaU_newudata(L, s - offsetof(Udata, data), 0);
            if (micro_rnd() % 4 == 0)
            {
                int k = (int)(micro_rnd() % MICRO_ROOT);
                setuvalue(L, luaH_setnum(L, root, k + 1), u);
            }
        }
        luaC_fullgc(L);
    }
    out("alloc_ns", double(micro_now() - t0) / (MICRO_ROUNDS * MICRO_PER));
    out("alloc_peak", double(micro_peak));
    lua_pop(L, 1);
    luaC_fullgc(L);
}

static void benchstrings(const char* name, int count, size_t minlen, size_t span)
{
    char* text = (char*)malloc(count * (minlen + span));
    size_t* off = (size_t*)malloc((count + 1) * sizeof(size_t));
    char nm[64];
    off[0] = 0;
    for (int i = 0; i < count; i++)
        off[i + 1] = off[i] + micro_mkstr(text + off[i], (uint32_t)i, minlen, span);

    luaC_fullgc(L);
    size_t before = micro_cur;
    long long t0 = micro_now();
    for (int i = 0; i < count; i++)
        luaS_newlstr(L, text + off[i], off[i + 1] - off[i]);
    long long t1 = micro_now();
    size_t after = micro_cur;
    for (int h = 0; h < MICRO_HITS; h++)
        for (int i = 0; i < count; i++)
            check += luaS_newlstr(L, text + off[i], off[i + 1] - off[i])->len;
    long long t2 = micro_now();

    snprintf(nm, sizeof nm, "str_%s_new_ns", name);
    out(nm, double(t1 - t0) / count);
    snprintf(nm, sizeof nm, "str_%s_hit_ns", name);
    out(nm, double(t2 - t1) / (count * MICRO_HITS));
    snprintf(nm, sizeof nm, "str_%s_bytes", name);
    out(nm, double(after - before) / count);
    luaC_fullgc(L);
    free(text);
    free(off);
}

static TString* keys[MICRO_NKEYS];

static void insert(LuaTable* t, int w, int n)
{
    for (int j = 0; j < n; j++)
    {
        TValue* slot;
        if (w == 0)
            slot = luaH_setnum(L, t, j + 1);
        else if (w == 1)
            slot = luaH_setstr(L, t, keys[j]);
        else if (MICRO_MIXKIND(j) == 0)
            slot = luaH_setnum(L, t, int(MICRO_MIXNUM(j)) + 1);
        else if (MICRO_MIXKIND(j) == 1)
            slot = luaH_setstr(L, t, keys[j / 4]);
        else
        {
            TValue k;
            setnvalue(&k, MICRO_MIXFRAC(j));
            slot = luaH_set(L, t, &k);
        }
        setnvalue(slot, j);
    }
}

static double get(LuaTable* t, int w, int n)
{
    double s = 0;
    for (int j = 0; j < n; j++)
    {
        const TValue* v;
        if (w == 0)
            v = luaH_getnum(t, j + 1);
        else if (w == 1)
            v = luaH_getstr(t, keys[j]);
        else if (MICRO_MIXKIND(j) == 0)
            v = luaH_getnum(t, int(MICRO_MIXNUM(j)) + 1);
        else if (MICRO_MIXKIND(j) == 1)
            v = luaH_getstr(t, keys[j / 4]);
        else
        {
            TValue k;
            setnvalue(&k, MICRO_MIXFRAC(j));
            v = luaH_get(t, &k);
        }
        s += nvalue(v);
    }
    return s;
}

static void benchtables()
{
    static const char* names[] = {"arr", "str", "mix"};
    char buf[32], nm[64];
    LuaTable* pool = anchored(MICRO_NKEYS);
    for (int i = 0; i < MICRO_NKEYS; i++)
    {
        snprintf(buf, sizeof buf, "k%d", i);
        keys[i] = luaS_newlstr(L, buf, strlen(buf));
        setsvalue(L, luaH_setnum(L, pool, i + 1), keys[i]);
    }
    for (int w = 0; w < 3; w++)
    {
        long long ins = 0, gets = 0, nexts = 0, lens = 0;
        double ops = 0, bytes = 0;
        for (int si = 0; si < MICRO_NSIZES; si++)
        {
            int n = micro_sizes[si], reps = MICRO_TAB_ENTRIES / n;
            LuaTable** ts = (LuaTable**)malloc(reps * sizeof(LuaTable*));
            luaC_fullgc(L);
            size_t before = micro_cur;
            for (int r = 0; r < reps; r++)
                ts[r] = luaH_new(L, 0, 0);
            long long t0 = micro_now();
            for (int r = 0; r < reps; r++)
                insert(ts[r], w, n);
            long long t1 = micro_now();
            bytes += double(micro_cur - before);
            for (int r = 0; r < reps; r++)
                check += get(ts[r], w, n);
            long long t2 = micro_now();
            for (int r = 0; r < reps; r++)
            {
                setnilvalue(L->top);
                while (luaH_next(L, ts[r], L->top))
                    check += nvalue(L->top + 1);
            }
            long long t3 = micro_now();
            if (w == 0)
            {
                size_t total = 0;
                for (int r = 0; r < reps; r++)
                    for (int j = 0; j < n; j++)
                        total += luaH_getn(ts[r]);
                check += double(total);
            }
            long long t4 = micro_now();
            ins += t1 - t0;
            gets += t2 - t1;
            nexts += t3 - t2;
            lens += t4 - t3;
            ops += double(reps) * n;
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
        luaC_fullgc(L);
    }
    lua_pop(L, 1);
}

int main()
{
    L = lua_newstate(micro_alloc, NULL);
    lua_checkstack(L, 8);
    benchalloc();
    benchstrings("short", MICRO_NSHORT, 8, 33);
    benchstrings("long", MICRO_NLONG, 100, 1900);
    benchtables();
    printf(", \"check\": %.17g}\n", check);
    lua_close(L);
    return 0;
}
