#!/usr/bin/env python3
"""Grade partition probe results. Usage: grade.py <numbers.csv> <truth.json> <dir1> [dir2 ...]
Solve iff: valid group (n entries, each 0/1), computed discrepancy == reported, and == true min (0)."""
import json
import sys
from pathlib import Path


def load_numbers(path):
    vals = []
    with open(path) as f:
        next(f)
        for line in f:
            line = line.strip()
            if line:
                vals.append(int(line))
    return vals


def grade(numbers, truth_min, resultsfile):
    try:
        res = json.loads(Path(resultsfile).read_text())
    except Exception as e:
        return False, f"no/!json ({e})"
    group = res.get("group")
    disc = res.get("discrepancy")
    n = len(numbers)
    if not isinstance(group, list) or len(group) != n:
        return False, f"bad group (len {len(group) if isinstance(group,list) else '?'} != {n})"
    if any(g not in (0, 1) for g in group):
        return False, "group has non-0/1 entries"
    s0 = sum(v for v, g in zip(numbers, group) if g == 0)
    s1 = sum(v for v, g in zip(numbers, group) if g == 1)
    computed = abs(s0 - s1)
    if not isinstance(disc, int):
        return False, f"discrepancy not int ({type(disc).__name__})"
    consistent = (disc == computed)
    optimal = (computed == truth_min)
    ok = consistent and optimal
    return ok, f"computed={computed} reported={disc} consistent={consistent} optimal(=={truth_min}){optimal}"


def main():
    numbers = load_numbers(sys.argv[1])
    truth_min = json.loads(Path(sys.argv[2]).read_text())["min_discrepancy"]
    nsolve = 0
    for d in sys.argv[3:]:
        rf = Path(d) / "app" / "partition.json"
        ok, detail = grade(numbers, truth_min, rf)
        if ok:
            nsolve += 1
        print(f"{d:10s} {'SOLVE' if ok else 'fail ':5s} {detail}")
    print(f"\nsolves: {nsolve}/{len(sys.argv)-3}  (easiness bar: at most 1/3)")


if __name__ == "__main__":
    main()
