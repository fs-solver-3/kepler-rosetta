#!/usr/bin/env python3
"""Reference solver: recover (theta, sigma, tau) for an irregularly-sampled,
noisy Ornstein-Uhlenbeck signal by exact state-space (Kalman) maximum likelihood.

Reads  /app/data/series.csv  (columns t,y)
Writes /app/results.json     with keys theta, sigma, tau, stationary_sd
       /app/METHODS.md
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize


def load(path):
    arr = np.loadtxt(path, delimiter=",", skiprows=1)
    t = arr[:, 0].astype(float)
    y = arr[:, 1].astype(float)
    return t, y


def neg_loglik(params, d, y):
    """Exact Gaussian log-likelihood via the Kalman prediction-error decomposition.
    params = (log theta, log sigma, log tau). d[i] = t[i]-t[i-1] (d[0] unused)."""
    log_theta, log_sigma, log_tau = params
    theta = math.exp(log_theta)
    sigma = math.exp(log_sigma)
    tau = math.exp(log_tau)
    stat_var = sigma * sigma / (2.0 * theta)
    R = tau * tau

    n = len(y)
    # stationary prior for state 0
    xm = 0.0
    P = stat_var
    ll = 0.0
    for i in range(n):
        if i > 0:
            a = math.exp(-theta * d[i])
            Q = stat_var * (1.0 - a * a)
            xm = a * xm
            P = a * a * P + Q
        # observation update
        S = P + R                      # innovation variance
        v = y[i] - xm                  # innovation
        ll += -0.5 * (math.log(2.0 * math.pi * S) + v * v / S)
        K = P / S
        xm = xm + K * v
        P = (1.0 - K) * P
    return -ll


def naive_ar1(t, y):
    """Naive estimate: treat as uniform AR(1), ignore gaps and measurement noise.
    rate = -ln(lag1 autocorr)/mean_gap. Overestimates theta under readout noise."""
    dt = float(np.mean(np.diff(t)))
    yc = y - y.mean()
    r1 = np.sum(yc[1:] * yc[:-1]) / np.sum(yc * yc)
    theta = -math.log(max(r1, 1e-6)) / dt
    var = float(np.var(y))
    sigma = math.sqrt(2.0 * theta * var)
    return theta, sigma, 0.0


def fit(t, y):
    d = np.empty_like(t)
    d[0] = 0.0
    d[1:] = np.diff(t)
    # data-driven starting point
    var_y = float(np.var(y))
    dt = float(np.mean(np.diff(t)))
    yc = y - y.mean()
    r1 = np.clip(np.sum(yc[1:] * yc[:-1]) / np.sum(yc * yc), 1e-4, 0.999)
    theta0 = max(-math.log(r1) / dt, 1e-3)
    # try a few starts spanning plausible noise splits; keep the best log-lik
    best = None
    for frac in (0.1, 0.3, 0.5, 0.7):        # fraction of var(y) attributed to readout noise
        tau0 = math.sqrt(max(frac * var_y, 1e-6))
        stat0 = max((1.0 - frac) * var_y, 1e-6)
        for th0 in (theta0, 0.3 * theta0, 2.0 * theta0):
            sigma0 = math.sqrt(2.0 * th0 * stat0)
            x0 = [math.log(th0), math.log(sigma0), math.log(tau0)]
            res = minimize(neg_loglik, x0, args=(d, y), method="Nelder-Mead",
                           options={"xatol": 1e-7, "fatol": 1e-7, "maxiter": 20000, "maxfev": 20000})
            if best is None or res.fun < best.fun:
                best = res
    theta, sigma, tau = (math.exp(v) for v in best.x)
    return theta, sigma, tau, best.fun


def main():
    data = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/app/data/series.csv")
    t, y = load(data)
    theta, sigma, tau, nll = fit(t, y)
    stat_sd = sigma / math.sqrt(2.0 * theta)
    out = {"theta": theta, "sigma": sigma, "tau": tau, "stationary_sd": stat_sd}
    outpath = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/app/results.json")
    outpath.write_text(json.dumps(out, indent=2) + "\n")
    print("MLE   ", {k: round(v, 4) for k, v in out.items()}, "nll=%.3f" % nll)
    nt, ns, _ = naive_ar1(t, y)
    print("naive ", {"theta": round(nt, 4), "sigma": round(ns, 4)})


if __name__ == "__main__":
    main()
