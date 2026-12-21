// Front-end benchmarks for the Luau reference: Luau's
// lexer, and Luau's parser (which also binds locals), on the Luau version
// of a generated program (frontgen.py). Mirrors tork/front.c. Peak
// memory counts every allocation made through operator new while parsing.

#include "Luau/Allocator.h"
#include "Luau/Lexer.h"
#include "Luau/Parser.h"

#include <malloc/malloc.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

#include <new>

static size_t cur, peak;

void* operator new(size_t n)
{
    void* p = malloc(n ? n : 1);
    if (!p)
        throw std::bad_alloc();
    cur += malloc_size(p);
    if (cur > peak)
        peak = cur;
    return p;
}

void operator delete(void* p) noexcept
{
    if (p)
    {
        cur -= malloc_size(p);
        free(p);
    }
}

void* operator new[](size_t n)
{
    return operator new(n);
}

void operator delete[](void* p) noexcept
{
    operator delete(p);
}

void operator delete(void* p, size_t) noexcept
{
    operator delete(p);
}

void operator delete[](void* p, size_t) noexcept
{
    operator delete(p);
}

static long long now()
{
    timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (long long)ts.tv_sec * 1000000000LL + ts.tv_nsec;
}

int main(int argc, char** argv)
{
    FILE* f = fopen(argv[1], "rb");
    int reps = argc > 2 ? atoi(argv[2]) : 20;
    if (!f)
        return 1;
    fseek(f, 0, SEEK_END);
    long n = ftell(f);
    fseek(f, 0, SEEK_SET);
    char* src = (char*)malloc(n);
    if (fread(src, 1, n, f) != (size_t)n)
        return 1;
    fclose(f);

    long long lex = -1, parse = -1;
    size_t tokens = 0, parsepeak = 0;
    for (int i = 0; i < reps; i++)
    {
        long long t0 = now();
        Luau::Allocator allocator;
        Luau::AstNameTable names(allocator);
        Luau::Lexer lexer(src, n, names);
        tokens = 0;
        while (lexer.next().type != Luau::Lexeme::Eof)
            tokens++;
        long long t = now() - t0;
        if (lex < 0 || t < lex)
            lex = t;
    }
    for (int i = 0; i < reps; i++)
    {
        size_t base = cur;
        peak = cur;
        long long t0 = now();
        {
            Luau::Allocator allocator;
            Luau::AstNameTable names(allocator);
            Luau::ParseResult result = Luau::Parser::parse(src, n, names, allocator);
            if (!result.errors.empty())
            {
                fprintf(stderr, "parse error %d: %s\n", result.errors[0].getLocation().begin.line + 1,
                        result.errors[0].getMessage().c_str());
                return 1;
            }
            long long t = now() - t0;
            if (parse < 0 || t < parse)
                parse = t;
        }
        parsepeak = peak - base;
    }
    printf("{\"lex_ns_per_byte\": %.6g, \"lex_ms\": %.6g, \"parse_ns_per_byte\": %.6g, "
           "\"parse_ms\": %.6g, \"parse_peak\": %zu, \"bytes\": %ld, \"tokens\": %zu}\n",
           (double)lex / n, lex / 1e6, (double)parse / n, parse / 1e6, parsepeak, n, tokens);
    free(src);
    return 0;
}
