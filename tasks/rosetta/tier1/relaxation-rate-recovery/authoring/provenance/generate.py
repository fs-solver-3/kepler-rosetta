#!/usr/bin/env python3
"""Generate an irregularly-sampled, noisy mean-reverting (OU) signal.

Continuous-time Ornstein-Uhlenbeck latent state, baseline-subtracted (mean 0):

    dX = -theta * X dt + sigma dW

observed at irregular times t_1 < t_2 < ... with additive readout noise:

    y_i = X(t_i) + eps_i,   eps_i ~ N(0, tau**2)

Exact discrete transition over a gap d = t_i - t_{i-1}:

    X_i = X_{i-1} * exp(-theta*d) + q,   q ~ N(0, (sigma**2/(2*theta))*(1-exp(-2*theta*d)))

Writes:
  environment/data/series.csv  (columns: t,y  -- the only thing the agent sees)
  tests/truth.json             (the hidden ground truth; stays in tests/)
  authoring/provenance/gen_report.txt
"""
import json
import math
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
TASK = HERE.parent.parent  # .../relaxation-rate-recovery

# --- true parameters (the "known result" for this T1) ---
THETA = 0.734      # relaxation rate (1/time)
SIGMA = 1.283      # diffusion / driving-noise intensity
TAU = 0.512        # readout (measurement) noise SD
N = 6000           # number of observations
MEAN_GAP = 0.30    # mean sampling interval (irregular, exponential gaps)
SEED = 20261224


def simulate(theta, sigma, tau, n, mean_gap, seed):
    rng = np.random.default_rng(seed)
    # irregular, strictly increasing timestamps from exponential gaps
    gaps = rng.exponential(mean_gap, size=n - 1)
    gaps = np.clip(gaps, 1e-3, None)
    t = np.concatenate([[0.0], np.cumsum(gaps)])
    stat_var = sigma * sigma / (2.0 * theta)
    x = np.empty(n)
    # start from the stationary distribution
    x[0] = rng.normal(0.0, math.sqrt(stat_var))
    for i in range(1, n):
        d = t[i] - t[i - 1]
        a = math.exp(-theta * d)
        qvar = stat_var * (1.0 - a * a)
        x[i] = a * x[i - 1] + rng.normal(0.0, math.sqrt(qvar))
    y = x + rng.normal(0.0, tau, size=n)
    return t, x, y, stat_var


def main():
    t, x, y, stat_var = simulate(THETA, SIGMA, TAU, N, MEAN_GAP, SEED)

    data_dir = TASK / "environment" / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    with open(data_dir / "series.csv", "w") as f:
        f.write("t,y\n")
        for ti, yi in zip(t, y):
            f.write(f"{ti:.6f},{yi:.6f}\n")

    truth = {
        "theta": THETA,
        "sigma": SIGMA,
        "tau": TAU,
        "stationary_sd": math.sqrt(stat_var),
        "n": N,
        "mean_gap": MEAN_GAP,
        "seed": SEED,
        "total_time": float(t[-1]),
    }
    tests_dir = TASK / "tests"
    tests_dir.mkdir(parents=True, exist_ok=True)
    (tests_dir / "truth.json").write_text(json.dumps(truth, indent=2) + "\n")

    report = [
        f"n={N} total_time={t[-1]:.2f} mean_gap(emp)={np.mean(np.diff(t)):.4f}",
        f"gap min/median/max={np.min(np.diff(t)):.4f}/{np.median(np.diff(t)):.4f}/{np.max(np.diff(t)):.4f}",
        f"theta={THETA} sigma={SIGMA} tau={TAU} stat_sd={math.sqrt(stat_var):.4f}",
        f"empirical var(y)={np.var(y):.4f}  var(x)={np.var(x):.4f}  (stat_var+tau^2={stat_var+TAU**2:.4f})",
        f"tau^2/var(y) = {TAU**2/np.var(y):.3f}  (noise share of observed variance)",
    ]
    (HERE / "gen_report.txt").write_text("\n".join(report) + "\n")
    print("\n".join(report))


if __name__ == "__main__":
    main()
