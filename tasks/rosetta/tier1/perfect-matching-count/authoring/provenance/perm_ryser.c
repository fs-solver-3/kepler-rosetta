/* Exact permanent of a 0/1 matrix by Gray-code Ryser, modulo one or more
 * primes, parallelised over subset ranges with OpenMP. Ground-truth generator
 * for perfect-matching-count: run once per prime (checkpointing) and combine
 * the residues by CRT in Python. Prints one line "<prime> <residue>" per prime.
 *
 *   gcc -O3 -march=native -fopenmp -o perm_ryser perm_ryser.c
 *   ./perm_ryser matrix.csv <prime1> [prime2 ...]
 *
 * matrix.csv: n rows of n comma-separated 0/1 values. n <= 62.
 */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <omp.h>

typedef unsigned long long u64;
typedef __uint128_t u128;

static int n;
static int A[64][64];

static inline u64 mulmod(u64 a, u64 b, u64 m) { return (u64)((u128)a * b % m); }

static u64 perm_mod(u64 m) {
    u64 N = 1ULL << n;
    u64 acc = 0;
#pragma omp parallel
    {
        int tid = omp_get_thread_num();
        int T = omp_get_num_threads();
        u64 lo = 1 + (u64)((double)(N - 1) * tid / T);
        u64 hi = 1 + (u64)((double)(N - 1) * (tid + 1) / T);
        u64 local = 0;
        if (lo < hi) {
            u64 g = lo ^ (lo >> 1);
            u64 row[64];
            for (int i = 0; i < n; i++) {
                u64 s = 0;
                for (int j = 0; j < n; j++)
                    if ((g >> j) & 1) s += A[i][j];
                row[i] = s % m;
            }
            u64 prevg = g;
            for (u64 k = lo; k < hi; k++) {
                if (k != lo) {
                    u64 gg = k ^ (k >> 1);
                    u64 diff = gg ^ prevg;
                    int j = __builtin_ctzll(diff);
                    if ((gg >> j) & 1) {
                        for (int i = 0; i < n; i++) { row[i] += A[i][j]; if (row[i] >= m) row[i] -= m; }
                    } else {
                        for (int i = 0; i < n; i++) { if (row[i] < (u64)A[i][j]) row[i] += m; row[i] -= A[i][j]; }
                    }
                    prevg = gg;
                    g = gg;
                }
                int bits = __builtin_popcountll(g);
                u64 prod = 1;
                for (int i = 0; i < n; i++) { prod = mulmod(prod, row[i], m); if (prod == 0) break; }
                if ((n - bits) & 1) local = (local + m - prod) % m;
                else local = (local + prod) % m;
            }
        }
#pragma omp critical
        { acc = (acc + local) % m; }
    }
    return acc;
}

int main(int argc, char **argv) {
    if (argc < 3) { fprintf(stderr, "usage: %s matrix.csv prime [prime ...]\n", argv[0]); return 2; }
    FILE *f = fopen(argv[1], "r");
    if (!f) { fprintf(stderr, "cannot open %s\n", argv[1]); return 2; }
    char line[8192];
    n = 0;
    while (fgets(line, sizeof line, f)) {
        if (line[0] == '\n' || line[0] == 0) continue;
        int col = 0;
        for (char *s = line; *s; s++)
            if (*s == '0' || *s == '1') A[n][col++] = *s - '0';
        if (col > 0) n++;
    }
    fclose(f);
    fprintf(stderr, "n=%d threads=%d\n", n, omp_get_max_threads());
    for (int t = 2; t < argc; t++) {
        u64 p = strtoull(argv[t], 0, 10);
        u64 r = perm_mod(p);
        printf("%llu %llu\n", p, r);
        fflush(stdout);
    }
    return 0;
}
