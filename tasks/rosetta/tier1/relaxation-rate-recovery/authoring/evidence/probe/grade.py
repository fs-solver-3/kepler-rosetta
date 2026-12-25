#!/usr/bin/env python3
"""Grade prototype probe results against truth. Usage: grade.py <truth.json> <dir1> [dir2 ...]
Prototype tolerances (relative): theta 0.25, sigma 0.18, tau 0.15."""
import json
import sys
from pathlib import Path

TOL = {"theta": 0.25, "sigma": 0.18, "tau": 0.15}


def grade(truth, resultsfile):
    try:
        res = json.loads(Path(resultsfile).read_text())
    except Exception as e:
        return None, f"no/!json ({e})"
    rows, ok_all = [], True
    for k, tol in TOL.items():
        tv = truth[k]
        v = res.get(k)
        if not isinstance(v, (int, float)):
            rows.append(f"{k}=MISSING"); ok_all = False; continue
        rel = abs(v - tv) / abs(tv)
        ok = rel <= tol
        ok_all = ok_all and ok
        rows.append(f"{k}={v:.4f}(rel{rel*100:.1f}%{'ok' if ok else 'X'})")
    return ok_all, "  ".join(rows)


def main():
    truth = json.loads(Path(sys.argv[1]).read_text())
    nsolve = 0
    for d in sys.argv[2:]:
        rf = Path(d) / "app" / "results.json"
        ok, detail = grade(truth, rf)
        if ok:
            nsolve += 1
        print(f"{d:28s} {'SOLVE' if ok else 'fail ':5s} {detail}")
    print(f"\nsolves: {nsolve}/{len(sys.argv)-2}  (easiness bar: at most 1/3)")


if __name__ == "__main__":
    main()
