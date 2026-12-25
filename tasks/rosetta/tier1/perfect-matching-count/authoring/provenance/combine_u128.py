#!/usr/bin/env python3
"""Combine the per-chunk partial sums printed by perm_u128 into the exact
permanent, and certify that the 128-bit result did not wrap.

Usage: combine_u128.py <matrix.csv> <chunks.txt> [residues.txt]

  chunks.txt    lines "<chunk> <C> <hi64> <lo64>" from perm_u128 (any order,
                duplicates allowed if identical); all C chunks must be present.
  residues.txt  optional lines "<prime> <residue>" from the independent modular
                implementation perm_ryser; each is checked against the result.

Certificate that no wrap occurred: the Bregman-Minc inequality
    perm(A) <= prod_i (r_i!)^(1/r_i)
for a 0/1 matrix with row sums r_i (applied to rows and to columns). If that
bound is below 2^128 the value computed modulo 2^128 is the exact permanent.

Prints the exact permanent on the last line as "PERMANENT <int>".
"""
import csv
import math
import sys

M128 = 1 << 128


def read_matrix(path):
    with open(path, newline="") as f:
        rows = [[int(x) for x in r] for r in csv.reader(f) if r]
    n = len(rows)
    assert all(len(r) == n for r in rows), "matrix is not square"
    assert all(x in (0, 1) for r in rows for x in r), "entries must be 0/1"
    return rows


def log2_bregman_minc(sums):
    # log2 of prod (r!)^(1/r); a zero row sum means the permanent is 0.
    if any(r == 0 for r in sums):
        return float("-inf")
    return sum(math.lgamma(r + 1) / r for r in sums) / math.log(2)


def main():
    A = read_matrix(sys.argv[1])
    n = len(A)
    chunks = {}
    C = None
    for line in open(sys.argv[2]):
        p = line.split()
        if len(p) != 4:
            continue
        c, cc, hi, lo = (int(x) for x in p)
        C = cc if C is None else C
        assert cc == C, "mixed chunk counts"
        v = (hi << 64) | lo
        assert chunks.get(c, v) == v, f"chunk {c} disagrees between runs"
        chunks[c] = v
    missing = [c for c in range(C) if c not in chunks]
    if missing:
        print(f"MISSING {len(missing)} of {C} chunks, e.g. {missing[:8]}")
        sys.exit(1)
    value = sum(chunks.values()) % M128

    row_sums = [sum(r) for r in A]
    col_sums = [sum(A[i][j] for i in range(n)) for j in range(n)]
    bound = min(log2_bregman_minc(row_sums), log2_bregman_minc(col_sums))
    print(f"n={n} chunks={C}")
    print(f"value mod 2^128      = {value}")
    print(f"log2(value)          = {math.log2(value) if value else float('-inf'):.3f}")
    print(f"log2(Bregman-Minc)   = {bound:.3f}  (must be < 128 for exactness)")
    if not bound < 127.5:
        print("CANNOT CERTIFY: Bregman-Minc bound is not below 2^128")
        sys.exit(1)
    if not math.log2(max(value, 1)) <= bound + 1e-6:
        print("INCONSISTENT: value exceeds the Bregman-Minc bound")
        sys.exit(1)

    if len(sys.argv) > 3:
        for line in open(sys.argv[3]):
            p = line.split()
            if len(p) != 2:
                continue
            prime, res = int(p[0]), int(p[1])
            ok = value % prime == res
            print(f"residue mod {prime}: independent={res} ours={value % prime} {'OK' if ok else 'MISMATCH'}")
            if not ok:
                sys.exit(1)
    print(f"PERMANENT {value}")


if __name__ == "__main__":
    main()
