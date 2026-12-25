#!/usr/bin/env python3
"""Characterise how hard the shipped instance is for the usual quick methods.
Shows that heuristics leave a large residue (so the shortcut fails the D*=0 check),
and whether an off-the-shelf MILP cracks it in a short budget."""
import heapq
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
TASK = HERE.parent.parent


def load():
    vals = []
    with open(TASK / "environment" / "data" / "numbers.csv") as f:
        next(f)
        for line in f:
            line = line.strip()
            if line:
                vals.append(int(line))
    return vals


def greedy(a):
    s = sorted(a, reverse=True)
    s0 = s1 = 0
    for v in s:
        if s0 <= s1:
            s0 += v
        else:
            s1 += v
    return abs(s0 - s1)


def karmarkar_karp(a):
    # max-heap of differences; repeatedly difference the two largest
    h = [-v for v in a]
    heapq.heapify(h)
    while len(h) > 1:
        x = -heapq.heappop(h)
        y = -heapq.heappop(h)
        heapq.heappush(h, -(x - y))
    return -h[0]


def kk_plus_search(a, millis=60000):
    # KK then a bounded local improvement (random ±1 flips / swaps) for `millis`
    rng = np.random.default_rng(0)
    n = len(a)
    arr = np.array(a, dtype=object)
    sign = np.where(rng.random(n) < 0.5, 1, -1).astype(np.int64)
    best = abs(int(sum(int(s) * int(v) for s, v in zip(sign, arr))))
    cur = sign.copy()
    curval = best
    t0 = time.time()
    while (time.time() - t0) * 1000 < millis and best > 0:
        i = rng.integers(n)
        newval = abs(int(sum(int(s) * int(v) for s, v in zip(cur, arr))) - 2 * int(cur[i]) * int(arr[i]))
        if newval <= curval:
            cur[i] = -cur[i]
            curval = newval
            if curval < best:
                best = curval
        else:
            cur[i] = -cur[i]  # try, then revert below
            # revert (hill climb only)
            cur[i] = -cur[i]
    return best


def try_milp(a, time_limit=120):
    try:
        from scipy.optimize import milp, LinearConstraint, Bounds
        import numpy as _np
    except Exception as e:
        return f"milp unavailable: {e}"
    n = len(a)
    T = sum(a)
    # vars: x_0..x_{n-1} in {0,1}, plus d >= 0 (discrepancy). minimize d.
    # d >= 2*sum(x a) - T  ->  2*sum(x a) - d <= T
    # d >= T - 2*sum(x a)  ->  2*sum(x a) + d >= T
    import numpy as _np
    af = _np.array([float(v) for v in a])
    c = _np.zeros(n + 1); c[-1] = 1.0
    A1 = _np.concatenate([2 * af, [-1.0]])   # <= T
    A2 = _np.concatenate([2 * af, [1.0]])    # >= T
    cons = [LinearConstraint(A1, -_np.inf, float(T)),
            LinearConstraint(A2, float(T), _np.inf)]
    integ = _np.ones(n + 1); integ[-1] = 0  # x integer, d continuous
    lb = _np.zeros(n + 1); ub = _np.concatenate([_np.ones(n), [_np.inf]])
    t0 = time.time()
    res = milp(c, constraints=cons, integrality=integ, bounds=Bounds(lb, ub),
               options={"time_limit": time_limit})
    dt = time.time() - t0
    return f"status={res.status} success={res.success} obj={res.fun} ({dt:.1f}s)"


def main():
    a = load()
    T = sum(a)
    print(f"n={len(a)} total={T}")
    print(f"greedy (LPT)         residue = {greedy(a)}")
    print(f"Karmarkar-Karp       residue = {karmarkar_karp(a)}")
    secs = int(sys.argv[1]) if len(sys.argv) > 1 else 30
    print(f"KK/flip local search residue = {kk_plus_search(a, secs*1000)}  ({secs}s budget)")
    print(f"scipy MILP (float):  {try_milp(a, time_limit=secs)}")
    print("(certified optimum discrepancy = 0)")


if __name__ == "__main__":
    main()
