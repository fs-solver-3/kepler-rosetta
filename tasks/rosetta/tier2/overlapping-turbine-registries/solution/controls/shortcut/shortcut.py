#!/usr/bin/env python3
"""Shortcut control: treat the four lists as if complete. Report the observed
count on at least one list for each stratum, with a token +-5% interval. This
ignores the turbines on no list entirely and must fail."""
import sys, csv, os, math
import numpy as np

def num(x):
    try:
        v = float(x); return v if math.isfinite(v) else np.nan
    except (ValueError, TypeError):
        return np.nan

def main():
    data_dir, out = sys.argv[1], sys.argv[2]
    rows = list(csv.DictReader(open(os.path.join(data_dir, "captures.csv"),
                                    newline="", encoding="utf-8")))
    st = np.array([r["state"] for r in rows])
    yr = np.array([num(r["commissioned_year"]) for r in rows])
    tn = np.array([num(r["project_n_turbines"]) for r in rows])
    counts = {
        "total": len(rows),
        "texas": int((st == "TX").sum()),
        "california": int((st == "CA").sum()),
        "legacy": int((yr <= 2004).sum()),
        "modern": int((yr >= 2018).sum()),
        "iowa": int((st == "IA").sum()),
        "big_project": int((tn >= 200).sum()),
    }
    with open(out, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["quantity", "estimate", "ci_low", "ci_high"])
        for k, v in counts.items():
            w.writerow([k, f"{v:.3f}", f"{0.95*v:.3f}", f"{1.05*v:.3f}"])

if __name__ == "__main__":
    main()
