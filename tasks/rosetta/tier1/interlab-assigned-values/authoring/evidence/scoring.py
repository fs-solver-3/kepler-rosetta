"""The three scored measures, as used by tests/test_outputs.py (kept in sync)."""
import csv

import numpy as np


def load_truth(path):
    with open(path) as fh:
        return {r["measurand_id"]: float(r["true_value_mg_per_kg"])
                for r in csv.DictReader(fh)}


def measures(truth, est):
    """est: {measurand_id: (value, lower, upper)} covering every truth key."""
    ids = sorted(truth)
    t = np.log([truth[k] for k in ids])
    v, lo, hi = (np.log([est[k][c] for k in ids]) for c in range(3))
    coverage = float(np.mean((lo <= t) & (t <= hi)))
    score = float(np.mean((hi - lo) + 20.0 * np.maximum(lo - t, 0)
                          + 20.0 * np.maximum(t - hi, 0)))
    rms = float(np.sqrt(np.mean((v - t) ** 2)))
    return coverage, score, rms
