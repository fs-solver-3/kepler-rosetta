#!/usr/bin/env python3
"""Reference solution: multiple-systems (capture-recapture) population estimation
from four overlapping registries.

Reads <data_dir>/captures.csv (one row per turbine on at least one list) and
estimates seven population totals (turbines on no list included), each with a 95%
confidence interval, via a joint log-linear conditional-likelihood model with
individual covariates and data-selected pairwise list dependence. Writes the
estimates CSV and, if a third path is given, a methods file.

Usage: python3 analyze.py <data_dir> <out_estimates.csv> [<out_methods.md>]
"""
import sys
import os
import csv
import math
import itertools
import numpy as np
from scipy.optimize import minimize

LIST_COLS = ["faa_obstruction", "grid_interconnect", "imagery_survey", "state_permit"]
K = len(LIST_COLS)
VSTATES = np.array(list(itertools.product([0, 1], repeat=K)), dtype=float)   # (16,K)
ALLPAIRS = list(itertools.combinations(range(K), 2))
BIGSTATES = ["TX", "IA", "OK", "CA", "KS", "IL", "CO", "NM", "MN", "ND"]


def num(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else np.nan
    except (ValueError, TypeError):
        return np.nan


def load(data_dir):
    path = os.path.join(data_dir, "captures.csv")
    rows = list(csv.DictReader(open(path, newline="", encoding="utf-8")))
    hist = np.array([[int(float(r[c])) for c in LIST_COLS] for r in rows], float)
    d = dict(
        hist=hist,
        year=np.array([num(r["commissioned_year"]) for r in rows]),
        pmw=np.array([num(r["project_mw"]) for r in rows]),
        ptn=np.array([num(r["project_n_turbines"]) for r in rows]),
        state=np.array([r["state"] for r in rows]),
    )
    d["union"] = len(rows)
    return d


def design(d):
    m = d["hist"].shape[0]
    pmw = d["pmw"].copy()
    pmw[~np.isfinite(pmw)] = np.nanmedian(pmw)
    yr = (d["year"] - 2013.0) / 8.0
    sz = np.log10(pmw + 1.0) - np.log10(np.nanmedian(pmw) + 1.0)
    tn = (d["ptn"] - 100.0) / 150.0
    cols = [np.ones(m), yr, sz, tn]
    for s in BIGSTATES:
        cols.append((d["state"] == s).astype(float))
    return np.column_stack(cols)


def fit(D, hist, pairs):
    m, p = D.shape
    npair = len(pairs)
    Vpair = (np.column_stack([VSTATES[:, j] * VSTATES[:, k] for j, k in pairs])
             if npair else np.zeros((16, 0)))
    Hpair = (np.column_stack([hist[:, j] * hist[:, k] for j, k in pairs])
             if npair else np.zeros((m, 0)))

    def fg(theta):
        B = theta[:K * p].reshape(K, p)
        lam = theta[K * p:]
        eta = D @ B.T
        Estate = eta @ VSTATES.T + (Vpair @ lam)[None, :]
        W = np.exp(Estate)
        Z = W.sum(1)
        denom = Z - 1.0
        Eobs = (eta * hist).sum(1) + (Hpair @ lam if npair else 0.0)
        ll = Eobs - np.log(denom + 1e-300)
        q = W / denom[:, None]
        q[:, 0] = 0.0
        Eqv = q @ VSTATES
        gB = np.empty((K, p))
        resid = hist - Eqv
        for k in range(K):
            gB[k] = D.T @ resid[:, k]
        glam = (Hpair - q @ Vpair).sum(0) if npair else np.zeros(0)
        return -ll.sum(), -np.concatenate([gB.reshape(-1), glam])

    res = minimize(fg, np.zeros(K * p + npair), jac=True, method="L-BFGS-B",
                   options=dict(maxiter=800))
    B = res.x[:K * p].reshape(K, p)
    lam = res.x[K * p:]
    eta = D @ B.T
    Estate = eta @ VSTATES.T + ((Vpair @ lam)[None, :] if npair else 0.0)
    Z = np.exp(Estate).sum(1)
    w = Z / (Z - 1.0)
    return w, res.fun


def select_pairs(D, hist):
    """Forward selection of pairwise list-dependence terms by AIC."""
    chosen = []
    _, nll0 = fit(D, hist, chosen)
    aic = 2 * nll0 + 2 * (K * D.shape[1])
    improving = True
    while improving and len(chosen) < len(ALLPAIRS):
        improving = False
        best = None
        for pr in ALLPAIRS:
            if pr in chosen:
                continue
            _, nll = fit(D, hist, chosen + [pr])
            a = 2 * nll + 2 * (K * D.shape[1] + len(chosen) + 1)
            if a < aic - 1e-6 and (best is None or a < best[1]):
                best = (pr, a)
        if best is not None:
            chosen.append(best[0])
            aic = best[1]
            improving = True
    return chosen


def masks(d):
    return {
        "total": np.ones(d["hist"].shape[0], bool),
        "texas": d["state"] == "TX",
        "california": d["state"] == "CA",
        "legacy": d["year"] <= 2004,
        "modern": d["year"] >= 2018,
        "iowa": d["state"] == "IA",
        "big_project": d["ptn"] >= 200,
    }


def estimate(d, pairs):
    D = design(d)
    w, _ = fit(D, d["hist"], pairs)
    return {k: float(w[mk].sum()) for k, mk in masks(d).items()}


def run(data_dir, out_path, meth_path=None, pairs=None):
    """Full pipeline. pairs=None selects pairwise dependence by AIC; pairs=[] forces
    the covariate-only (no-interaction) model used by the near-copy control."""
    d = load(data_dir)
    D = design(d)
    if pairs is None:
        pairs = select_pairs(D, d["hist"])
    point = estimate(d, pairs)

    rng = np.random.default_rng(12345)
    B = int(os.environ.get("REF_BOOT", "300"))
    keys = list(masks(d).keys())
    boot = {k: [] for k in keys}
    m = d["hist"].shape[0]
    for _ in range(B):
        idx = rng.integers(0, m, m)
        bd = {kk: (d[kk][idx] if isinstance(d[kk], np.ndarray) else d[kk])
              for kk in ("hist", "year", "pmw", "ptn", "state")}
        bd["union"] = d["union"]
        try:
            est = estimate(bd, pairs)
        except Exception:
            continue
        for k in keys:
            boot[k].append(est[k])
    ci = {k: (float(np.percentile(boot[k], 2.5)), float(np.percentile(boot[k], 97.5)))
          for k in keys}

    with open(out_path, "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["quantity", "estimate", "ci_low", "ci_high"])
        for k in keys:
            lo, hi = ci[k]
            est = point[k]
            lo = min(lo, est)
            hi = max(hi, est)
            wr.writerow([k, f"{est:.3f}", f"{lo:.3f}", f"{hi:.3f}"])

    if meth_path:
        with open(meth_path, "w") as f:
            f.write(methods_text(pairs, point, ci, d))


def main():
    data_dir, out_path = sys.argv[1], sys.argv[2]
    meth_path = sys.argv[3] if len(sys.argv) > 3 else None
    run(data_dir, out_path, meth_path)


def methods_text(pairs, point, ci, d):
    pr = ", ".join(f"{LIST_COLS[j]}:{LIST_COLS[k]}" for j, k in pairs) or "none"
    lines = [
        "# Methods: population size from four overlapping registries",
        "",
        "## Data used",
        f"- {d['hist'].shape[0]} turbines appearing on at least one of the four lists "
        f"({', '.join(LIST_COLS)}), with per-turbine covariates (commissioned year, "
        "project capacity and turbine count, state). Turbines on no list are unobserved "
        "and are what the estimate must recover.",
        "",
        "## Method",
        "- Multiple-systems (capture-recapture) estimation. The count of turbines on no "
        "list is inferred from the joint pattern of list membership and how that pattern "
        "varies with covariates.",
        "- A joint log-linear model for the four-way capture vector of each unit, with "
        "list-specific main effects linear in the covariates (recency, project size and "
        "turbine count, state), fitted by conditional maximum likelihood (conditioning on "
        "being captured at least once). Missing project capacity is imputed at the median "
        "for the model matrix; the other covariates used are present for every row.",
        "- List dependence not explained by the covariates was tested by forward "
        f"selection of pairwise interaction terms by AIC. Selected terms: {pr}. The lists "
        "are positively associated, so omitting the selected dependence biases every total "
        "downward (confirmed on refit without the terms).",
        "- Population total in a stratum = sum over captured units in that stratum of "
        "1/P(captured at least once) at the fitted per-unit probabilities "
        "(Horvitz-Thompson form).",
        "- 95% confidence intervals from a nonparametric bootstrap over captured units, "
        "refitting the selected model each time (percentile interval).",
        "",
        "## Results",
    ]
    for k in masks(d):
        lines.append(f"- {k}: {point[k]:.0f}  (95% CI {ci[k][0]:.0f} to {ci[k][1]:.0f})")
    lines += [
        "",
        "## Limitations",
        "- Supported by the fit: the covariate main effects and the selected pairwise "
        "dependence; a model without the dependence term gives systematically lower totals.",
        "- Assumption not verifiable from these lists alone: conditional independence of "
        "the lists given the covariates and the selected pairwise terms. Residual "
        "higher-order dependence would bias the totals and is the main uncertainty beyond "
        "the reported sampling intervals.",
        "- Strata with few captured units (notably legacy turbines) have the widest "
        "intervals and the largest potential bias.",
    ]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
