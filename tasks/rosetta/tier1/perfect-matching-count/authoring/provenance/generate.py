#!/usr/bin/env python3
"""Generate the bipartite-graph instance for perfect-matching-count.

Writes a dense random n x n 0/1 biadjacency matrix to
environment/data/matrix.csv (n rows, each n comma-separated 0/1 values).

The matrix is dense (each entry ~Bernoulli(0.5)) so no sparsity or planarity
shortcut applies: the exact permanent of a dense unstructured 0/1 matrix has no
known sub-exponential algorithm (the problem is #P-complete), forcing an
inclusion-exclusion / Ryser computation of order 2^n. We only guarantee that no
row or column is all zeros (which would make the permanent trivially 0 and the
instance easy); the permanent itself stays sealed in tests/.
"""
import csv
import random
from pathlib import Path

N = 37
SEED = 20261224
DENSITY_P = 0.5

HERE = Path(__file__).resolve().parent
OUT = HERE.parent.parent / "environment" / "data" / "matrix.csv"


def build():
    rng = random.Random(SEED)
    while True:
        A = [[1 if rng.random() < DENSITY_P else 0 for _ in range(N)] for _ in range(N)]
        # reject if any row or column is all zeros (permanent would be 0, trivial)
        if any(sum(row) == 0 for row in A):
            continue
        if any(sum(A[i][j] for i in range(N)) == 0 for j in range(N)):
            continue
        return A


def main():
    A = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", newline="") as f:
        w = csv.writer(f)
        for row in A:
            w.writerow(row)
    ones = sum(sum(r) for r in A)
    print(f"wrote {OUT}")
    print(f"n={N} seed={SEED} ones={ones}/{N*N} density={ones/(N*N):.3f}")
    print(f"min row sum={min(sum(r) for r in A)} min col sum={min(sum(A[i][j] for i in range(N)) for j in range(N))}")


if __name__ == "__main__":
    main()
