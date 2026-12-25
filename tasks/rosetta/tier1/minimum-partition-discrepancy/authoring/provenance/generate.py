#!/usr/bin/env python3
"""Generate a hard number-partitioning instance with a PLANTED perfect partition.

We want a multiset of n positive integers whose minimum 2-partition discrepancy
    D* = min over 2-colourings of | sum(group0) - sum(group1) |
is known with certainty. We plant a signing eps in {-1,+1}^n with
sum(eps_i a_i) = 0 by starting from random values and distributing the residual
across many jobs, so every value stays in [1, V) and looks uniform. Then D* = 0
(it cannot be negative, and 0 is achieved), a certified optimum independent of
any search.

Writes:
  environment/data/numbers.csv   (one integer per line, header 'value'; agent sees this)
  tests/truth.json               (D*=0, n, V, total; hidden)
  authoring/provenance/planted_partition.json   (the planted signing; hidden from agent)
  authoring/provenance/gen_report.txt
"""
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
TASK = HERE.parent.parent

N = 96                 # number of integers
M_BITS = 96            # values drawn from [1, 2**M_BITS); density n/M_BITS = 1 (hardest)
SEED = 420241224


def rand_bigints(rng, n, m_bits):
    """n independent uniform integers in [1, 2**m_bits), as exact Python ints."""
    V = 1 << m_bits
    limbs = (m_bits + 31) // 32
    draws = rng.integers(0, 1 << 32, size=(n, limbs), dtype=np.uint64)
    out = []
    for row in draws:
        x = 0
        for limb in row:
            x = (x << 32) | int(limb)
        x = (x % (V - 1)) + 1          # in [1, V-1]
        out.append(x)
    return out


def plant(n, m_bits, seed):
    rng = np.random.default_rng(seed)
    V = 1 << m_bits
    # balanced +-1 signing
    eps = np.array([1] * (n // 2) + [-1] * (n - n // 2), dtype=np.int64)
    rng.shuffle(eps)
    # initial uniform big-int values in [1, V)
    a = rand_bigints(rng, n, m_bits)
    eps_i = [int(e) for e in eps]
    R = sum(e * int(v) for e, v in zip(eps_i, a))  # residual signed sum, want 0
    # distribute the residual across same-sign jobs, capping each step, until R==0
    idx = list(range(n))
    cap = V // 4
    passes = 0
    while R != 0:
        passes += 1
        rng.shuffle(idx)
        for i in idx:
            if R == 0:
                break
            # changing a[i] by delta changes R by eps_i[i]*delta
            want = -eps_i[i] * R                       # desired delta to kill R
            lo, hi = 1 - int(a[i]), (V - 1) - int(a[i])  # keep a[i] in [1, V-1]
            step = max(lo, min(hi, want))
            # cap magnitude so the correction spreads over many jobs
            if step > cap:
                step = cap
            elif step < -cap:
                step = -cap
            if step == 0:
                continue
            a[i] = int(a[i]) + step
            R += eps_i[i] * step
        if passes > 10000:
            raise RuntimeError("did not converge")
    assert sum(e * int(v) for e, v in zip(eps_i, a)) == 0
    # group label: 0 if eps==+1 else 1
    group = [(0 if e == 1 else 1) for e in eps_i]
    return [int(v) for v in a], group, V


def main():
    a, group, V = plant(N, M_BITS, SEED)
    # shuffle order so the planted structure is not positional
    rng = np.random.default_rng(SEED ^ 0x9E3779B9)
    perm = rng.permutation(len(a))
    a = [a[i] for i in perm]
    group = [group[i] for i in perm]

    s0 = sum(v for v, g in zip(a, group) if g == 0)
    s1 = sum(v for v, g in zip(a, group) if g == 1)
    total = sum(a)
    assert s0 == s1 and s0 + s1 == total

    data_dir = TASK / "environment" / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    with open(data_dir / "numbers.csv", "w") as f:
        f.write("value\n")
        for v in a:
            f.write(f"{v}\n")

    tests_dir = TASK / "tests"
    tests_dir.mkdir(parents=True, exist_ok=True)
    (tests_dir / "truth.json").write_text(json.dumps(
        {"min_discrepancy": 0, "n": N, "m_bits": M_BITS, "total": total, "seed": SEED},
        indent=2) + "\n")

    (HERE / "planted_partition.json").write_text(json.dumps(
        {"group": group, "discrepancy": 0}, indent=2) + "\n")

    vals = np.array(a, dtype=object)
    report = [
        f"n={N} m_bits={M_BITS} V=2^{M_BITS}",
        f"total={total}  half={total // 2}  total_even={total % 2 == 0}",
        f"min value={min(a)}  max value={max(a)}  V-1={V-1}",
        f"distinct values={len(set(a))} of {N}",
        f"planted group sizes: {group.count(0)}/{group.count(1)}  sums equal: {s0==s1}",
        f"min_discrepancy (certified) = 0",
    ]
    (HERE / "gen_report.txt").write_text("\n".join(report) + "\n")
    print("\n".join(report))


if __name__ == "__main__":
    main()
