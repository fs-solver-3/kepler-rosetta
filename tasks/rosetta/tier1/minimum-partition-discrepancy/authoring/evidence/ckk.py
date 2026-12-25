#!/usr/bin/env python3
"""Complete Karmarkar-Karp (CKK) with time budget: the standard exact method for
number partitioning. Reports whether it finds the perfect partition (discrepancy 0)
and how long it took. If CKK cracks the instance quickly, the instance is too easy.

Usage: ckk.py <csv> <time_limit_sec>
"""
import sys
import time


def load(path):
    vals = []
    with open(path) as f:
        next(f)
        for line in f:
            line = line.strip()
            if line:
                vals.append(int(line))
    return vals


def ckk(nums, time_limit):
    nums = sorted(nums, reverse=True)
    best = [sum(nums)]            # best discrepancy found so far
    nodes = [0]
    t0 = time.time()
    deadline = t0 + time_limit
    timed_out = [False]

    def recurse(arr):
        # arr sorted descending
        nodes[0] += 1
        if best[0] == 0:
            return
        if time.time() > deadline:
            timed_out[0] = True
            return
        if len(arr) == 1:
            if arr[0] < best[0]:
                best[0] = arr[0]
            return
        # prune: if largest >= sum of the rest, best achievable here is largest - rest
        rest = sum(arr[1:])
        if arr[0] >= rest:
            d = arr[0] - rest
            if d < best[0]:
                best[0] = d
            return
        x, y = arr[0], arr[1]
        tail = arr[2:]
        # branch 1: put x and y in different sets -> difference |x-y|
        diff = x - y
        # insert diff into tail (descending)
        b1 = tail[:]
        _insort_desc(b1, diff)
        recurse(b1)
        if best[0] == 0 or timed_out[0]:
            return
        # branch 2: put x and y in the same set -> sum x+y
        s = x + y
        b2 = tail[:]
        _insort_desc(b2, s)
        recurse(b2)

    recurse(nums)
    return best[0], nodes[0], time.time() - t0, timed_out[0]


def _insort_desc(arr, v):
    lo, hi = 0, len(arr)
    while lo < hi:
        mid = (lo + hi) // 2
        if arr[mid] > v:
            lo = mid + 1
        else:
            hi = mid
    arr.insert(lo, v)


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "environment/data/numbers.csv"
    tl = float(sys.argv[2]) if len(sys.argv) > 2 else 60.0
    nums = load(path)
    best, nodes, dt, to = ckk(nums, tl)
    print(f"n={len(nums)}  CKK best discrepancy = {best}")
    print(f"nodes explored = {nodes}  time = {dt:.1f}s  timed_out = {to}")
    print("SOLVED (found perfect partition)" if best == 0 else "did NOT find perfect partition in budget")


if __name__ == "__main__":
    main()
