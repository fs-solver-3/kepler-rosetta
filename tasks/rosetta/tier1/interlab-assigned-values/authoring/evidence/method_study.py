"""Offline study behind the hidden limits.

    python method_study.py <task_dir> [seed ...]

For the shipped data (no seed) or for replicate draws written by
provenance/generate.py, runs the reference, a second valid analysis and a set
of plausible but flawed analyses, and prints the three scored measures:
coverage, mean interval score and RMS log error.
"""
import csv
import math
import statistics
import sys
from pathlib import Path

import numpy as np

here = Path(__file__).resolve().parent
task = Path(sys.argv[1])
sys.path.insert(0, str(task / "solution"))
sys.path.insert(0, str(here))
import analyze  # noqa: E402
import alt_method  # noqa: E402
from scoring import load_truth, measures  # noqa: E402

Q90 = analyze.Q90


def to_est(triples):
    return {m: (np.exp(t), np.exp(t - Q90 * s), np.exp(t + Q90 * s)) for m, t, s in triples}


def consensus(data_dir, truth):
    """Per-material median of the laboratory means with a MAD-based interval."""
    vals = {}
    with open(Path(data_dir) / "results.csv") as fh:
        for row in csv.DictReader(fh):
            vals.setdefault(row["measurand_id"], []).append(math.log(float(row["mean_mg_per_kg"])))
    out = []
    for m in truth:
        z = vals[m]
        med = statistics.median(z)
        mad = 1.4826 * statistics.median(abs(v - med) for v in z)
        out.append((m, med, 1.2533 * mad / math.sqrt(len(z))))
    return out


def run_all(data_dir, truth_path):
    d = analyze.load(data_dir)
    truth = load_truth(truth_path)
    variants = [
        ("reference", lambda: analyze.analyse(d)),
        ("second valid analysis (alt_method)", lambda: alt_method.analyse(d)),
        ("extraction deficit ignored", lambda: analyze.analyse(d, use_method=False)),
        ("no drift (offsets and jumps only)", lambda: analyze.analyse(d, use_drift=False)),
        ("no change points (offset + drift per lab)", lambda: analyze.analyse(d, detect_changes=False)),
        ("no drift, no change points", lambda: analyze.analyse(d, use_drift=False, detect_changes=False)),
        ("no anchoring on reference values", lambda: analyze.analyse(d, use_references=False)),
    ]
    out = [(label,) + measures(truth, to_est(analyze.per_measurand(d, f()))) for label, f in variants]
    out.append(("per material: median + MAD",) + measures(truth, to_est(consensus(data_dir, truth))))
    return out


if __name__ == "__main__":
    seeds = sys.argv[2:]
    places = ([(task / "environment" / "data", task / "tests" / "truth.csv", "shipped")]
              if not seeds else
              [(here / "replicates" / f"seed_{s}",
                here / "replicates" / f"seed_{s}" / "truth.csv", f"seed {s}")
               for s in seeds])
    for data_dir, truth_path, name in places:
        print(f"== {name}")
        for label, cov, score, rms in run_all(data_dir, truth_path):
            print(f"  {label:42s} coverage {cov:.3f}  score {score:.4f}  rms {rms:.4f}")
