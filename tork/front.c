/* SPDX-License-Identifier: Apache-2.0. Copyright (c) 2026 Erick Jung. */
/*
** Front-end benchmarks for Tork: lexing, and parsing
** with name resolution, of a generated program (frontgen.py). Mirrors
** luau/front.cpp. Prints one JSON line:
**
**   lex_ns_per_byte    lexing time per source byte
**   lex_ms             lexing time for the whole program
**   parse_ns_per_byte  parse and resolve time per source byte
**   parse_ms           parse and resolve time for the whole program
**   parse_peak         peak bytes held from the allocator while parsing
*/
#define _POSIX_C_SOURCE 200112L

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include "tkc_ast.h"
#include "tkc_lex.h"

static size_t cur, peak;

static void *alloc(void *ud, void *ptr, size_t osize, size_t nsize)
{
    (void)ud;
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
#ifdef CLOCK_UPTIME_RAW
    clock_gettime(CLOCK_UPTIME_RAW, &ts); /* nanoseconds on macOS, as steady_clock */
#else
    clock_gettime(CLOCK_MONOTONIC, &ts);
#endif
    return (long long)ts.tv_sec * 1000000000LL + ts.tv_nsec;
}

int main(int argc, char **argv)
{
    FILE *f = fopen(argv[1], "rb");
    int reps = argc > 2 ? atoi(argv[2]) : 20, i;
    long n;
    char *src;
    long long t0, lex = -1, parse = -1;
    size_t tokens = 0;
    if (f == NULL)
        return 1;
    fseek(f, 0, SEEK_END);
    n = ftell(f);
    fseek(f, 0, SEEK_SET);
    src = (char *)malloc((size_t)n);
    if (fread(src, 1, (size_t)n, f) != (size_t)n)
        return 1;
    fclose(f);

    /* Best of reps, each on a fresh name table, as a compile would be. */
    for (i = 0; i < reps; i++) {
        tkc_C C;
        tkc_Lex lx;
        jmp_buf jb;
        long long t;
        tkc_init(&C, alloc, NULL, "front");
        C.jmp = &jb;
        if (setjmp(jb) != 0) {
            fprintf(stderr, "lex error %u:%u: %s\n", C.errline, C.errcol, C.errmsg);
            return 1;
        }
        t0 = now();
        tkc_setup(&C);
        tkc_lexinit(&lx, &C, src, (size_t)n);
        tokens = 0;
        while (lx.tok.t != TKC_EOF) {
            tkc_next(&lx);
            tokens++;
        }
        t = now() - t0;
        if (lex < 0 || t < lex)
            lex = t;
        tkc_release(&C);
    }
    for (i = 0; i < reps; i++) {
        tkc_C C;
        tkc_Func *fn;
        long long t;
        peak = cur = 0;
        tkc_init(&C, alloc, NULL, "front");
        t0 = now();
        if (tkc_front(&C, src, (size_t)n, 1, &fn) != TK_OK) {
            fprintf(stderr, "parse error %u:%u: %s\n", C.errline, C.errcol, C.errmsg);
            return 1;
        }
        t = now() - t0;
        if (parse < 0 || t < parse)
            parse = t;
        tkc_release(&C);
    }
    printf("{\"lex_ns_per_byte\": %.6g, \"lex_ms\": %.6g, \"parse_ns_per_byte\": %.6g, "
           "\"parse_ms\": %.6g, \"parse_peak\": %zu, \"bytes\": %ld, \"tokens\": %zu}\n",
           (double)lex / n, lex / 1e6, (double)parse / n, parse / 1e6, peak, n, tokens);
    free(src);
    return 0;
}
