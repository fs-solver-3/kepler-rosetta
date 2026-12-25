/* Exact permanent of a 0/1 matrix by Gray-code Ryser in unsigned 128-bit
 * arithmetic. All operations are ring operations modulo 2^128, so the result
 * is perm(A) mod 2^128, which IS perm(A) whenever perm(A) < 2^128 (checked
 * separately with the Bregman-Minc bound in combine_u128.py).
 *
 * The 2^n subsets are split into C contiguous chunks (C a power of two); each
 * chunk re-derives its Gray-code start state, so chunks are independent and
 * the run is resumable: every finished chunk prints one line
 *     <chunk> <C> <hi64> <lo64>
 * with the chunk's signed partial sum modulo 2^128.
 *
 *   gcc -O3 -march=native -fopenmp -o perm_u128 perm_u128.c
 *   ./perm_u128 matrix.csv [log2_chunks=8] [first_chunk=0] [last_chunk=C-1]
 *
 * n <= 40 (row sums <= n, and the four 64-bit partial products of at most 10
 * factors each stay below 40^10 < 2^64).
 */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <omp.h>

typedef unsigned long long u64;
typedef unsigned __int128 u128;

#define MAXN 40
static int n;
static int A[MAXN][MAXN];
/* delta[s][j][i]: amount added to row sum i when column j is added (s=1) or
 * removed (s=0); removal is the two's-complement negative. */
static u64 delta[2][MAXN][MAXN] __attribute__((aligned(32)));

static u128 chunk_sum(u64 lo, u64 hi) {
    u64 row[MAXN] __attribute__((aligned(32)));
    u64 g = lo ^ (lo >> 1);
    for (int i = 0; i < MAXN; i++) row[i] = 0;
    for (int j = 0; j < n; j++)
        if ((g >> j) & 1)
            for (int i = 0; i < n; i++) row[i] += (u64)A[i][j];
    u128 acc = 0;
    int b1 = 10, b2 = 20, b3 = 30; /* group boundaries; groups of <= 10 rows */
    if (b1 > n) b1 = n;
    if (b2 > n) b2 = n;
    if (b3 > n) b3 = n;
    for (u64 k = lo; k < hi; k++) {
        if (k != lo) {
            u64 gg = k ^ (k >> 1);
            int j = __builtin_ctzll(gg ^ g);
            const u64 *d = delta[(gg >> j) & 1][j];
            for (int i = 0; i < MAXN; i++) row[i] += d[i];
            g = gg;
        }
        u64 c1 = 1, c2 = 1, c3 = 1, c4 = 1;
        for (int i = 0; i < b1; i++) c1 *= row[i];
        for (int i = b1; i < b2; i++) c2 *= row[i];
        for (int i = b2; i < b3; i++) c3 *= row[i];
        for (int i = b3; i < n; i++) c4 *= row[i];
        u128 prod = ((u128)c1 * c2) * ((u128)c3 * c4);
        /* popcount(gray(k)) has the parity of k, so the Ryser sign
         * (-1)^(n-|S|) depends only on the parity of n-k. */
        if ((n - (int)(k & 1)) & 1) acc -= prod; else acc += prod;
    }
    return acc;
}

int main(int argc, char **argv) {
    if (argc < 2) { fprintf(stderr, "usage: %s matrix.csv [log2_chunks] [first] [last]\n", argv[0]); return 2; }
    FILE *f = fopen(argv[1], "r");
    if (!f) { fprintf(stderr, "cannot open %s\n", argv[1]); return 2; }
    char line[8192];
    n = 0;
    int ncol = -1;
    while (fgets(line, sizeof line, f)) {
        int col = 0;
        for (char *s = line; *s; s++)
            if (*s == '0' || *s == '1') { if (n < MAXN && col < MAXN) A[n][col] = *s - '0'; col++; }
        if (col == 0) continue;
        if (ncol < 0) ncol = col;
        if (col != ncol) { fprintf(stderr, "ragged row %d\n", n); return 2; }
        n++;
    }
    fclose(f);
    if (n != ncol || n < 1 || n > MAXN) { fprintf(stderr, "bad shape %d x %d\n", n, ncol); return 2; }
    int lc = argc > 2 ? atoi(argv[2]) : 8;
    if (lc > n) lc = n;
    long C = 1L << lc;
    long first = argc > 3 ? atol(argv[3]) : 0;
    long last = argc > 4 ? atol(argv[4]) : C - 1;
    for (int j = 0; j < MAXN; j++)
        for (int i = 0; i < MAXN; i++) {
            u64 a = (i < n && j < n) ? (u64)A[i][j] : 0;
            delta[1][j][i] = a;
            delta[0][j][i] = (u64)0 - a;
        }
    long ones = 0;
    for (int i = 0; i < n; i++) for (int j = 0; j < n; j++) ones += A[i][j];
    fprintf(stderr, "n=%d ones=%ld chunks=%ld range=[%ld,%ld] threads=%d\n", n, ones, C, first, last, omp_get_max_threads());
    u64 N = 1ULL << n;
    u64 step = N >> lc;
#pragma omp parallel for schedule(dynamic, 1)
    for (long c = first; c <= last; c++) {
        u128 s = chunk_sum(step * (u64)c, step * (u64)(c + 1));
#pragma omp critical
        {
            printf("%ld %ld %llu %llu\n", c, C, (u64)(s >> 64), (u64)s);
            fflush(stdout);
        }
    }
    return 0;
}
