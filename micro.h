/* SPDX-License-Identifier: Apache-2.0. Copyright (c) 2026 Erick Jung. */
/*
** Shared parts of the data-structure micro-benchmarks: the
** Luau host (luau/micro.cpp) and the Tork host (tork/micro.c)
** include this file so both do exactly the same work. Each host prints one
** JSON line of metrics; bench.py --micro compares them.
**
**   alloc_ns        allocate one object of mixed size, and collect it
**   alloc_peak      peak heap bytes during the allocation workload
**   str_*_ns        intern a new string / find an interned one (short, long)
**   str_*_bytes     heap bytes per interned string (short, long)
**   tab_<w>_<op>_ns per entry: insert, get, next, len (array only)
**   tab_<w>_bytes   heap bytes per entry, over tables of many sizes
**
** Heap bytes are bytes held from the host allocator, as in the workload
** benchmarks.
*/
#ifndef BENCH_MICRO_H
#define BENCH_MICRO_H

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define MICRO_ROUNDS 40
#define MICRO_PER 20000
#define MICRO_ROOT 512
#define MICRO_NSHORT 200000
#define MICRO_NLONG 4000
#define MICRO_HITS 5
#define MICRO_NKEYS 10000
#define MICRO_TAB_ENTRIES 400000 /* per size, for timing */
#define MICRO_MEM_ENTRIES 20000  /* per size, for memory */

static const int micro_sizes[] = {3, 5, 10, 50, 100, 700, 1000, 10000};
#define MICRO_NSIZES ((int)(sizeof micro_sizes / sizeof micro_sizes[0]))

static uint64_t micro_rng = 0x9E3779B97F4A7C15ull;

static uint32_t micro_rnd(void)
{
    micro_rng ^= micro_rng >> 12;
    micro_rng ^= micro_rng << 25;
    micro_rng ^= micro_rng >> 27;
    return (uint32_t)((micro_rng * 0x2545F4914F6CDD1Dull) >> 32);
}

/* Total object size: a multiple of 16 (Luau rounds userdata payloads to
   16), mostly small, some medium, a few over 1 KB. */
static size_t micro_objsize(void)
{
    uint32_t r = micro_rnd() % 100;
    if (r < 70)
        return 32 + 16 * (micro_rnd() % 7);
    if (r < 95)
        return 144 + 16 * (micro_rnd() % 56);
    return 1040 + 16 * (micro_rnd() % 192);
}

/* The i-th distinct string of length minlen + (i * 7) % span. */
static size_t micro_mkstr(char *buf, uint32_t i, size_t minlen, size_t span)
{
    size_t len = minlen + (i * 7u) % span, j;
    int n = snprintf(buf, 16, "%u:", i);
    for (j = (size_t)n; j < len; j++)
        buf[j] = (char)('a' + (i + j) % 26);
    return len;
}

static long long micro_now(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (long long)ts.tv_sec * 1000000000LL + ts.tv_nsec;
}

static size_t micro_cur, micro_peak;

static void *micro_alloc(void *ud, void *ptr, size_t osize, size_t nsize)
{
    (void)ud;
    if (nsize == 0) {
        free(ptr);
        micro_cur -= osize;
        return NULL;
    }
    ptr = realloc(ptr, nsize);
    if (ptr != NULL) {
        micro_cur = micro_cur - osize + nsize;
        if (micro_cur > micro_peak)
            micro_peak = micro_cur;
    }
    return ptr;
}

/* Mixed keys: entry j is a dense number (half), a string (a quarter), or a
   fractional number (a quarter). */
#define MICRO_MIXKIND(j) ((j) % 4 < 2 ? 0 : (j) % 4 == 2 ? 1 : 2)
#define MICRO_MIXNUM(j) ((double)((j) / 4 * 2 + (j) % 4))
#define MICRO_MIXFRAC(j) ((double)(j) * 7.5 + 0.25)

#endif
