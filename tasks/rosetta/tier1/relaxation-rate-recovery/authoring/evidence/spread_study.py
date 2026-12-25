#!/usr/bin/env python3
"""Sampling-spread study: fit the correct state-space MLE and the naive AR(1) on
many independent realizations with the SAME true parameters, to calibrate the
grading tolerances and confirm the naive method is reliably rejected.

Usage: python3 spread_study.py <n_reps>
"""
import math
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.optimize import minimize

THETA, SIGMA, TAU = 0.734, 1.283, 0.512
N, MEAN_GAP = 6000, 0.30


def simulate(seed):
    rng = np.random.default_rng(seed)
    gaps = np.clip(rng.exponential(MEAN_GAP, size=N - 1), 1e-3, None)
    t = np.concatenate([[0.0], np.cumsum(gaps)])
    stat_var = SIGMA * SIGMA / (2.0 * THETA)
    x = np.empty(N)
    x[0] = rng.normal(0.0, math.sqrt(stat_var))
    for i in range(1, N):
        a = math.exp(-THETA * (t[i] - t[i - 1]))
        x[i] = a * x[i - 1] + rng.normal(0.0, math.sqrt(stat_var * (1 - a * a)))
    y = x + rng.normal(0.0, TAU, size=N)
    return t, y


def nll(params, d, y):
    lt, ls, lta = params
    theta, sigma, tau = math.exp(lt), math.exp(ls), math.exp(lta)
    stat_var = sigma * sigma / (2.0 * theta)
    R = tau * tau
    xm, P, ll = 0.0, stat_var, 0.0
    for i in range(len(y)):
        if i > 0:
            a = math.exp(-theta * d[i])
            P = a * a * P + stat_var * (1 - a * a)
            xm = a * xm
        S = P + R
        v = y[i] - xm
        ll += -0.5 * (math.log(2 * math.pi * S) + v * v / S)
        K = P / S
        xm += K * v
        P = (1 - K) * P
    return -ll


def mle(t, y):
    d = np.empty_like(t); d[0] = 0.0; d[1:] = np.diff(t)
    var_y = float(np.var(y)); dt = float(np.mean(np.diff(t)))
    yc = y - y.mean()
    r1 = np.clip(np.sum(yc[1:] * yc[:-1]) / np.sum(yc * yc), 1e-4, 0.999)
    th0 = max(-math.log(r1) / dt, 1e-3)
    best = None
    for frac in (0.2, 0.5):
        tau0 = math.sqrt(max(frac * var_y, 1e-6))
        sig0 = math.sqrt(2 * th0 * max((1 - frac) * var_y, 1e-6))
        x0 = [math.log(th0), math.log(sig0), math.log(tau0)]
        r = minimize(nll, x0, args=(d, y), method="Nelder-Mead",
                     options={"xatol": 1e-6, "fatol": 1e-6, "maxiter": 8000, "maxfev": 8000})
        if best is None or r.fun < best.fun:
            best = r
    return [math.exp(v) for v in best.x]


def naive(t, y):
    dt = float(np.mean(np.diff(t)))
    yc = y - y.mean()
    r1 = np.sum(yc[1:] * yc[:-1]) / np.sum(yc * yc)
    theta = -math.log(max(r1, 1e-6)) / dt
    sigma = math.sqrt(2 * theta * float(np.var(y)))
    return [theta, sigma, 1e-6]


def one(seed):
    t, y = simulate(seed)
    return mle(t, y), naive(t, y)


def main():
    reps = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    seeds = list(range(1000, 1000 + reps))
    with ProcessPoolExecutor(max_workers=4) as ex:
        res = list(ex.map(one, seeds))
    mles = np.array([r[0] for r in res])
    naives = np.array([r[1] for r in res])
    truth = np.array([THETA, SIGMA, TAU])
    names = ["theta", "sigma", "tau"]
    print(f"reps={reps}  truth theta/sigma/tau = {THETA}/{SIGMA}/{TAU}\n")
    print("=== correct state-space MLE ===")
    for j, nm in enumerate(names):
        col = mles[:, j]
        rel = (col - truth[j]) / truth[j]
        print(f"{nm:6s} mean={col.mean():.4f} sd={col.std(ddof=1):.4f} "
              f"relbias={rel.mean()*100:+.1f}% rel-sd={rel.std(ddof=1)*100:.1f}% "
              f"max|rel|={np.max(np.abs(rel))*100:.1f}%")
    print("\n=== naive AR(1) (uniform, noise-blind) ===")
    for j, nm in enumerate(names):
        col = naives[:, j]
        rel = (col - truth[j]) / truth[j]
        print(f"{nm:6s} mean={col.mean():.4f} min-rel={np.min(rel)*100:+.1f}% "
              f"max-rel={np.max(rel)*100:+.1f}%")


if __name__ == "__main__":
    main()
