"""Moves one reference estimate just past its accepted error.

The live-tree estimate is lowered by 19,523 trees, which stays inside the
reference interval; the interval and the other seven rows are left unchanged.
"""
import csv
import sys

SHIFT = {"live_trees": -19523.0}

with open(sys.argv[1], newline="", encoding="utf-8") as fh:
    rows = list(csv.reader(fh))
with open(sys.argv[2], "w", newline="\n", encoding="utf-8") as fh:
    fh.write(",".join(rows[0]) + "\n")
    for name, est, low, high in rows[1:]:
        est = float(est) + SHIFT.get(name, 0.0)
        fh.write(f"{name},{est:.6f},{low},{high}\n")
