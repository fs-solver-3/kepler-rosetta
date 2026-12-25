"""Summarises replicates.npz: errors, interval widths and limit checks per analysis."""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "tests"))
import grading  # noqa: E402

z = np.load(os.path.join(HERE, "replicates.npz"), allow_pickle=True)
res, truth = z["res"], z["truth"]
methods, quantities = list(z["methods"]), list(z["quantities"])
n_rep = res.shape[1]
print(f"{n_rep} replicate samples, seeds {int(z['first_seed'])} to {int(z['first_seed']) + n_rep - 1}\n")
pd.set_option("display.width", 200)

rel = (res[..., 0] - truth) / truth
half = (res[..., 2] - res[..., 1]) / 2 / truth
cover = (res[..., 1] <= truth) & (truth <= res[..., 2])
sd = rel[0].std(axis=0, ddof=1)

print("Relative sampling SD of the reference estimate (percent):")
print(pd.Series(100 * sd, index=quantities).round(2).to_string(), "\n")
for m, name in enumerate(methods):
    tab = pd.DataFrame(
        {
            "bias_pct": 100 * rel[m].mean(0),
            "bias_in_sd": rel[m].mean(0) / sd,
            "abs_err_p50_pct": 100 * np.quantile(np.abs(rel[m]), 0.5, axis=0),
            "abs_err_p95_pct": 100 * np.quantile(np.abs(rel[m]), 0.95, axis=0),
            "abs_err_max_pct": 100 * np.abs(rel[m]).max(0),
            "half_p01_pct": 100 * np.quantile(half[m], 0.01, axis=0),
            "half_p50_pct": 100 * np.quantile(half[m], 0.5, axis=0),
            "half_p99_pct": 100 * np.quantile(half[m], 0.99, axis=0),
            "coverage": cover[m].mean(0),
        },
        index=quantities,
    )
    print(name)
    print(tab.round(3).to_string(), "\n")

if all(v > 0 for v in grading.MAX_REL_ERROR.values()):
    lim = np.array([float(grading.MAX_REL_ERROR[q]) for q in quantities])
    lo = np.array([float(grading.HALF_WIDTH[q][0]) for q in quantities])
    hi = np.array([float(grading.HALF_WIDTH[q][1]) for q in quantities])
    est_ok = np.abs(rel) <= lim
    int_ok = cover & (half >= lo) & (half <= hi)
    print("Share of replicate samples on which each check is met, and all sixteen:")
    for m, name in enumerate(methods):
        tab = pd.DataFrame({"estimate": est_ok[m].mean(0), "interval": int_ok[m].mean(0)}, index=quantities)
        print(name, "all sixteen:", round(float((est_ok[m].all(1) & int_ok[m].all(1)).mean()), 3))
        print(tab.round(3).T.to_string(), "\n")
