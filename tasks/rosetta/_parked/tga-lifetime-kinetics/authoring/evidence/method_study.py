"""Offline calibration study for the hidden limit.

Runs the reference pipeline and several alternatives on the shipped data and
prints log10(predicted / true) for every case.

    python method_study.py <task_dir>
"""
import json
import sys
from pathlib import Path

import numpy as np

task = Path(sys.argv[1])
sys.path.insert(0, str(task / "solution"))
import analyze  # noqa: E402

truth = json.loads((task / "tests" / "truth.json").read_text())
data = task / "environment" / "data"

VARIANTS = [
    ("reference: 2 steps, step 2 autocatalytic (Cn)", dict(model="cn")),
    ("independent: 2 steps, step 2 Sestak-Berggren", dict(model="sb")),
    ("2 steps, both n-th order", dict(model="nth")),
    ("Cn, no temperature correction", dict(model="cn", use_lag=False)),
    ("Cn, lag without sample heat capacity", dict(model="cn", mass_lag=False)),
    ("Cn, no blank subtraction", dict(model="cn", use_blank=False)),
    ("single n-th order step", dict(model="single")),
    ("single step, raw data", dict(model="single", use_lag=False, use_blank=False)),
]

only = sys.argv[2:] or None
for label, opts in VARIANTS:
    if only and not any(o in label for o in only):
        continue
    preds, p, rms = analyze.run(data, **opts)
    errs = {c: np.log10(preds[c] / truth[c]["time_h"]) for c in truth}
    print(f"{label}\n   rms={rms:.2e}  " +
          "  ".join(f"{c}:{e:+.3f}" for c, e in errs.items()))
    print("   " + " ".join(f"{k}={v:.4g}" for k, v in p.items()))
