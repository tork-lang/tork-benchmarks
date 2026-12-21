/* SPDX-License-Identifier: Apache-2.0. Copyright (c) 2026 Erick Jung. */
/*
** Front-end benchmarks for Lua 5.5: Lua's lexer (luaX_next over the whole
** source), and its parser on the Lua version of a generated program
** (frontgen.py). Lua parses and generates code in one pass, so its parse
** time includes code generation. Peak memory counts every block the state's
** allocator holds while parsing, beyond what it held before.
*/
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include "lua.h"
#include "lauxlib.h"
#include "lstate.h"
#include "ltable.h"
#include "llex.h"
#include "lparser.h"
#include "lzio.h"

static size_t cur, peak;

static void *alloc(void *ud, void *ptr, size_t osize, size_t nsize)
{
    (void)ud;
    if (ptr == NULL)
        osize = 0;
    if (nsize == 0) {
        free(ptr);
        cur -= osize;
        return NULL;
    }
    ptr = realloc(ptr, nsize);
    if (ptr) {
        cur = cur - osize + nsize;
        if (cur > peak)
            peak = cur;
    }
    return ptr;
}

static long long now(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (long long)ts.tv_sec * 1000000000LL + ts.tv_nsec;
}

typedef struct Src {
    const char *s;
    size_t n;
    int done;
} Src;

static const char *reader(lua_State *L, void *ud, size_t *size)
{
    Src *src = (Src *)ud;
    (void)L;
    if (src->done) {
        *size = 0;
        return NULL;
    }
    src->done = 1;
    *size = src->n;
    return src->s;
}

static size_t tokens;

/* Runs under lua_pcall: lexes the source given as a light userdata. */
static int lexall(lua_State *L)
{
    Src *src = (Src *)lua_touserdata(L, 1);
    ZIO z;
    Mbuffer buff;
    Dyndata dyd;
    LexState ls;
    TString *name;
    lua_pushliteral(L, "=front");
    name = tsvalue(s2v(L->top.p - 1));
    lua_createtable(L, 0, 0); /* the scanner's anchor table */
    memset(&dyd, 0, sizeof dyd);
    luaZ_init(L, &z, reader, src);
    luaZ_initbuffer(L, &buff);
    ls.h = hvalue(s2v(L->top.p - 1));
    ls.buff = &buff;
    ls.dyd = &dyd;
    luaX_setinput(L, &ls, &z, name, zgetc(&z));
    tokens = 0;
    for (;;) {
        luaX_next(&ls);
        if (ls.t.token == TK_EOS)
            break;
        tokens++;
    }
    luaZ_freebuffer(L, &buff);
    return 0;
}

int main(int argc, char **argv)
{
    FILE *f = fopen(argv[1], "rb");
    int reps = argc > 2 ? atoi(argv[2]) : 20, i;
    long n;
    char *text;
    long long lex = -1, parse = -1;
    size_t parsepeak = 0;
    lua_State *L;
    if (!f)
        return 1;
    fseek(f, 0, SEEK_END);
    n = ftell(f);
    fseek(f, 0, SEEK_SET);
    text = (char *)malloc((size_t)n);
    if (fread(text, 1, (size_t)n, f) != (size_t)n)
        return 1;
    fclose(f);
    L = lua_newstate(alloc, NULL, luaL_makeseed(NULL));

    for (i = 0; i < reps; i++) {
        Src src = {text, (size_t)n, 0};
        long long t0 = now(), t;
        lua_pushcfunction(L, lexall);
        lua_pushlightuserdata(L, &src);
        if (lua_pcall(L, 1, 0, 0) != LUA_OK) {
            fprintf(stderr, "lex error: %s\n", lua_tostring(L, -1));
            return 1;
        }
        t = now() - t0;
        if (lex < 0 || t < lex)
            lex = t;
        lua_gc(L, LUA_GCCOLLECT, 0);
    }
    for (i = 0; i < reps; i++) {
        size_t base;
        long long t0, t;
        lua_gc(L, LUA_GCCOLLECT, 0);
        lua_gc(L, LUA_GCSTOP);
        base = cur;
        peak = cur;
        t0 = now();
        if (luaL_loadbuffer(L, text, (size_t)n, "=front") != LUA_OK) {
            fprintf(stderr, "parse error: %s\n", lua_tostring(L, -1));
            return 1;
        }
        t = now() - t0;
        if (parse < 0 || t < parse)
            parse = t;
        parsepeak = peak - base;
        lua_pop(L, 1);
        lua_gc(L, LUA_GCRESTART);
    }
    printf("{\"lex_ns_per_byte\": %.6g, \"lex_ms\": %.6g, \"parse_ns_per_byte\": %.6g, "
           "\"parse_ms\": %.6g, \"parse_peak\": %zu, \"bytes\": %ld, \"tokens\": %zu}\n",
           (double)lex / n, lex / 1e6, (double)parse / n, parse / 1e6, parsepeak, n, tokens);
    lua_close(L);
    free(text);
    return 0;
}
