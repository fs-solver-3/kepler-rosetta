#!/usr/bin/env python3
"""Estimate eight street-tree totals, means and percentages from one season.

usage: python3 estimate.py SEASON_DIR OUTPUT_CSV        (see METHODS.md)
"""
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

BOROUGHS = ["Manhattan", "Bronx", "Brooklyn", "Queens", "Staten Island"]
N_NTA = {"Manhattan": 16, "Bronx": 20, "Brooklyn": 28, "Queens": 32,
         "Staten Island": 12}
QUANTITIES = ["live_trees", "dead_and_stumps", "mean_dbh_in", "large_trees",
              "poor_condition_pct", "planetree_live", "manhattan_live",
              "oak_pct"]
UNIT = {"inch": 1.0, "circumference": np.pi, "cm": 2.54}
KNOTS = (4.0, 12.0, 30.0)

# Working variance parameters of the prediction model.  They only shape the
# weights; the variances behind the intervals are estimated from each season.
REL_U, REL_V, CORR = 0.17, 0.25, 0.4   # neighbourhood level and slope
VAR_A, VAR_B = -3.5, 3.2           # block variance as a function of the mean


# --------------------------------------------------------------------------
# reading
# --------------------------------------------------------------------------
def read_season(d):
    f = pd.read_csv(os.path.join(d, "frame_blocks.csv"),
                    dtype={"borough": str, "nta": str}, keep_default_na=False)
    s = pd.read_csv(os.path.join(d, "sample_blocks.csv"),
                    dtype={"borough": str, "nta": str, "disposition": str},
                    keep_default_na=False)
    t = pd.read_csv(os.path.join(d, "trees.csv"), dtype=str,
                    keep_default_na=False)
    for c in ("borough", "nta"):
        f[c] = f[c].str.strip()
    f["block_id"] = pd.to_numeric(f["block_id"]).astype(np.int64)
    f["trees_2005"] = pd.to_numeric(f["trees_2005"],
                                    errors="coerce").fillna(0.0).astype(float)
    f = f.drop_duplicates("block_id").sort_values("block_id")
    s["block_id"] = pd.to_numeric(s["block_id"]).astype(np.int64)
    s["disposition"] = s["disposition"].str.strip().str.lower()
    s = s.drop_duplicates("block_id")[["block_id", "disposition"]]
    s = s.merge(f, on="block_id", how="inner").sort_values("block_id")
    for c in ("status", "species", "condition"):
        t[c] = t[c].str.strip()
    t["block_id"] = pd.to_numeric(t["block_id"]).astype(np.int64)
    t["tree_id"] = pd.to_numeric(t["tree_id"]).astype(np.int64)
    t["dbh_in"] = pd.to_numeric(t["dbh_in"], errors="coerce").fillna(0.0)
    return f.reset_index(drop=True), s.reset_index(drop=True), t


# --------------------------------------------------------------------------
# checks of the season against the protocol
# --------------------------------------------------------------------------
def remove_double_uploads(t, info):
    n = len(t)
    dup = t.duplicated(["block_id", "tree_id"])
    info["double_upload_sessions"] = int(t.loc[dup, "block_id"].nunique())
    t = t[~dup]
    info["double_upload_records"] = n - len(t)
    return t.sort_values(["block_id", "tree_id"]).reset_index(drop=True)


def convert(entry, unit):
    if unit == "inch":
        return entry
    d = np.round(entry / UNIT[unit])
    return np.where(entry > 0, np.maximum(d, 1.0), 0.0)


def find_units(t, info):
    """Unit of every neighbourhood's diameter entries.

    1. The arborists rate EVERY live tree with a true diameter of 18-60 in and
       only every k-th other one, so the set of rated trees shows which
       reading of the entries is right.
    2. Circumference and centimetres can tie on 1.  If the entries are whole
       inches times pi (or 2.54), rounded, they miss most other integers; that
       pattern is evidence when it is there and neutral when it is not.
    3. What is left is settled by the typical size of the trees elsewhere."""
    live = (t["status"] == "Alive").values
    rated = (t["condition"] != "").values
    entry = t["dbh_in"].values.astype(float)
    out = entry.copy()
    groups = t.groupby("nta").indices
    whole = np.arange(1, 400)
    lattice = {u: np.round(whole * c) for u, c in UNIT.items()}
    ll, size = {}, {}
    for nta, idx in groups.items():
        i = idx[live[idx]]
        e = entry[idx][entry[idx] >= 1]
        for u in UNIT:
            d = convert(entry[i], u)
            big = (d >= 18) & (d <= 60)
            r = rated[i]
            v = (np.sum(big & r) * np.log(0.99)
                 + np.sum(big & ~r) * np.log(0.01)
                 + np.sum(~big & r) * np.log(0.17)
                 + np.sum(~big & ~r) * np.log(0.83))
            if u != "inch":
                on = np.isin(e, lattice[u])
                fit = np.sum(on) * np.log(UNIT[u]) + np.sum(~on) * np.log(0.01)
                v += np.logaddexp(np.log(0.5), np.log(0.5) + min(fit, 50.0))
            ll[nta, u] = v
            size[nta, u] = (np.mean(np.log(d[d > 0])) if (d > 0).any()
                            else np.nan)
    plain = [size[n, "inch"] for n in groups
             if ll[n, "inch"] == max(ll[n, u] for u in UNIT)]
    centre = np.nanmedian(plain) if plain else 2.1
    units, margin = {}, {}
    for nta, idx in groups.items():
        sc = {u: ll[nta, u] - 0.5 * (np.nan_to_num(size[nta, u] - centre)
                                     / 0.35) ** 2 for u in UNIT}
        best = max(sc, key=sc.get)
        if sc[best] - sc["inch"] < 3.0:
            best = "inch"
        units[nta] = best
        margin[nta] = sc[best] - max(v for u, v in sc.items() if u != best)
        out[idx] = convert(entry[idx], best)
    info["units"] = {k: v for k, v in units.items() if v != "inch"}
    info["unit_smallest_margin"] = min(margin.items(), key=lambda q: q[1])
    return out


def rating_weights(t, info):
    """Weight of each rated live tree: 1 for 18-60 in, else list / rated."""
    live = (t["status"] == "Alive").values
    rated = (t["condition"] != "").values & live
    d = t["dbh"].values
    big = live & (d >= 18) & (d <= 60)
    oth = np.flatnonzero(live & ~big)
    w = np.where(rated & big, 1.0, 0.0)
    # large trees without a rating: spread over the rated large ones
    if rated[big].any():
        w[rated & big] = big.sum() / rated[big].sum()
    pos = np.flatnonzero(rated[oth])
    info["large_unrated"] = int((big & ~rated).sum())
    if len(pos) == 0:
        info["rating_interval"] = None
        return w
    gaps = np.diff(pos)
    k = int(np.bincount(gaps).argmax()) if len(gaps) else 5
    share = float(np.mean(gaps == k)) if len(gaps) else 1.0
    info["rating_interval"] = k
    info["rating_interval_share"] = share
    if share >= 0.98:
        w[oth[pos]] = len(oth) / len(pos)
    else:                                   # interval differs between places
        g = pd.Series(rated[oth].astype(float)).groupby(t["nta"].values[oth])
        rate = (g.transform("sum") + 1.0) / (
            g.transform("size") + len(oth) / len(pos))
        w[oth[pos]] = 1.0 / rate.values[pos]
    return w


def systematic_loglik(size, n, chosen):
    """(log-likelihood, mismatches, inclusion probabilities) of the selected
    neighbourhoods of one borough under stage 1 with the given sizes."""
    size = size.sort_index().astype(float)
    cert, rem, k = [], size, n
    while k > 0 and len(rem):
        c = rem[rem >= rem.sum() / k]
        if not len(c):
            break
        cert += list(c.index)
        rem = rem.drop(c.index)
        k = n - len(cert)
    pi = pd.Series(1.0, index=size.index)
    miss = sum(c not in chosen for c in cert)
    if k <= 0 or not len(rem):
        miss += sum(c in chosen for c in rem.index)
        pi[rem.index] = 1e-9
        return (0.0 if miss == 0 else -np.inf), miss, pi
    step = rem.sum() / k
    pi[rem.index] = rem / step
    cu = np.concatenate([[0.0], np.cumsum(rem.values)])
    cut = np.unique(np.concatenate([[0.0, step], np.mod(cu, step)]))
    mid, length = (cut[1:] + cut[:-1]) / 2, np.diff(cut)
    sel = np.array([i in chosen for i in rem.index])
    ok, best = 0.0, 0
    for u, ln in zip(mid, length):
        hit = np.searchsorted(cu, u + step * np.arange(k), side="right") - 1
        m = int(sel[np.minimum(hit, len(sel) - 1)].sum())
        best = max(best, m)
        if m == k and ln > 1e-9 * step:
            ok += ln
    miss += k - best
    if miss == 0 and sel.sum() == k and ok > 0:
        return float(np.log(ok / step)), 0, pi
    return -np.inf, miss, pi


def find_stage1(f, s, info):
    """Which size did the central office's script use?"""
    res = {}
    for name in ("trees_2005", "block_faces"):
        ll, miss = 0.0, 0
        for b in BOROUGHS:
            g = f[f["borough"] == b].groupby("nta")["trees_2005"]
            size = g.sum() if name == "trees_2005" else g.size()
            chosen = set(s.loc[s["borough"] == b, "nta"])
            if not len(size) or not chosen:
                continue
            a, m, _ = systematic_loglik(size, N_NTA[b], chosen)
            ll += a
            miss += m
        res[name] = (miss, -ll)
    info["stage1_mismatch"] = {k: v[0] for k, v in res.items()}
    best = info["stage1_size"] = min(res, key=res.get)
    info["pi"] = {}
    for b in BOROUGHS:
        g = f[f["borough"] == b].groupby("nta")["trees_2005"]
        size = g.sum() if best == "trees_2005" else g.size()
        if len(size):
            info["pi"].update(systematic_loglik(size, N_NTA[b], set())[2])
    # a neighbourhood that the rule could not have selected
    for a in s["nta"].unique():
        info["pi"][a] = max(info["pi"][a], 1e-3)


# --------------------------------------------------------------------------
# block faces without an inventory
# --------------------------------------------------------------------------
def draw_diagnostic(f, s, info):
    """Report only: are the assigned block faces like a random draw?  The
    estimates adjust for the 2005 count whatever the answer."""
    rk = f.groupby("nta")["trees_2005"].rank()
    rk.index = f["block_id"]
    z = {}
    for a, q in s.groupby("nta"):
        r = rk[f.loc[f["nta"] == a, "block_id"]].values
        N, n = len(r), len(q)
        v = r.var(ddof=1) * (1 - n / N) / n if N > 1 else 0.0
        if v > 0:
            z[a] = (rk[q["block_id"]].mean() - r.mean()) / v ** 0.5
    z = pd.Series(z, dtype=float)
    info["draw_mean_z"] = float(z.mean())
    info["draw_sd_z"] = float(z.std())
    info["draw_favours_few_trees"] = sorted(z.index[z < -3])


def spline(x):
    return np.column_stack([np.ones(len(x)), x == 0, x]
                           + [np.maximum(x - k, 0) for k in KNOTS])


def wls(X, y, w, ridge=0.0):
    A = X * w[:, None]
    pen = np.diag(ridge + 1e-8 * np.ones(X.shape[1]))
    return np.linalg.lstsq(A.T @ X + pen, A.T @ y, rcond=None)[0]


def size_terms(n):
    """n, n*log n, n*log+(n/20), n^2 for a number of records n."""
    n = np.asarray(n, float)
    return np.column_stack([n, n * np.log(np.maximum(n, 1)),
                            n * np.log(np.maximum(n, 20) / 20), n ** 2])


def polymul(a, b, n):
    return np.convolve(a, b)[:n]


def resolve_sessions(s, info):
    """Classify every not_completed block face as a lost session or a block
    face passed over, and predict the records of the lost sessions.

    Adds columns p_lost (1 for completed rows), m0, m1, m2 (expected
    size_terms of the number of records), Vhat (variance of that number) and
    omega (1 / probability that a session of that length was not lost)."""
    comp = s["done"].values
    T = s["T"].values.astype(float)
    x = s["trees_2005"].values
    n = len(s)
    runs = []            # (nta, rows, gap or None)
    nta_rows = s.groupby("nta").indices
    rn_min, rn_max = s["rn_min"].values, s["rn_max"].values
    zero = x == 0
    boro = pd.factorize(s["borough"])[0]
    seen = {}
    for nta, idx in nta_rows.items():
        prev, run = 0, []
        for i in idx:
            if not comp[i]:
                run.append(i)
            elif T[i] > 0:
                gap = int(rn_min[i]) - prev - 1
                if run:
                    runs.append((nta, run, max(gap, 0)))
                prev, run = int(rn_max[i]), []
        if run:
            runs.append((nta, run, None))
        seen[nta] = prev
    flagged = {r[0] for r in runs if r[2] == 0}
    info["passed_over_ntas"] = sorted(flagged)
    info["not_completed"] = int((~comp).sum())

    p_lost = np.where(comp, 1.0, 0.0)
    M = np.zeros((n, 4))                     # E[phi(T)] of the lost sessions
    ntas = list(nta_rows)
    code = {a: j for j, a in enumerate(ntas)}
    nj = s["nta"].map(code).values
    # starting values
    lost_n = np.zeros(len(ntas))
    lost_k = np.zeros(len(ntas))
    for nta, run, gap in runs:
        if gap:
            lost_n[code[nta]] += min(len(run), gap)
    opened = np.array([seen[a] for a in ntas], float)
    rho = np.zeros(n)
    flag_row = np.array([a in flagged for a in s["nta"]])
    Tmax = int(max(T.max(), max([r[2] or 0 for r in runs] + [1]))) + 1
    grid = np.arange(Tmax + 1)
    phi = size_terms(grid)
    omega = np.ones(n)
    c = np.flatnonzero(comp)
    if not (~comp).any():
        s["p_lost"], s["omega"], s["Vhat"] = p_lost, omega, 0.0
        s[["m0", "m1", "m2"]] = size_terms(T)[:, :3]
        info["hazard"] = 0.0
        return
    for it in range(4):
        d, R = lost_n, np.maximum(opened + lost_k, 1.0)
        hbar = d.sum() / R.sum()
        if hbar > 0:                         # gamma-Poisson shrinkage
            best = None
            for a in (0.3, 0.6, 1, 2, 4, 8, 16, 32, 64):
                q = stats.nbinom.logpmf(np.round(d), a,
                                        a / (a + hbar * R)).sum()
                if best is None or q > best[0]:
                    best = (q, a)
            a = best[1]
            hj = (d + a) / (R + a / hbar)
        else:
            hj = np.zeros(len(ntas))
        h = np.minimum(hj[nj], 0.2)
        omega = np.exp(np.minimum(-T * np.log1p(-h), 3.0))
        omega[~comp] = 0.0
        # mean records given the 2005 count, borough and neighbourhood
        mu = np.zeros(n)
        X = spline(x)
        for b in np.unique(boro):
            r = boro == b
            rc = r & comp
            if rc.sum() < 12:
                rc = comp
            mu[r] = X[r] @ wls(X[rc], T[rc], omega[rc] / (4 + x[rc]))
        mu = np.maximum(mu, 1.0)
        num = np.bincount(nj[c], omega[c] * T[c], len(ntas))
        den = np.bincount(nj[c], omega[c] * mu[c], len(ntas))
        mu = mu * ((num + 80) / (den + 80))[nj]
        lm = np.log(mu)
        if flagged and it:                   # who was passed over
            r = np.flatnonzero(flag_row)
            Z = np.column_stack([np.ones(len(r)), np.log1p(x[r]) - 2])
            yy = np.where(comp[r], 0.0, 1 - p_lost[r])
            be = np.array([-2.0, 1.0])
            P0 = np.diag([0.05, 0.25])
            for _ in range(25):
                pr = 1 / (1 + np.exp(-Z @ be))
                H = (Z * (pr * (1 - pr))[:, None]).T @ Z + P0
                st = np.linalg.solve(H, Z.T @ (yy - pr)
                                     - P0 @ (be - np.array([-2.0, 1.0])))
                be = be + np.clip(st, -2, 2)
            rho[r] = np.clip(1 / (1 + np.exp(-Z @ be)), 0.001, 0.999)
        elif flagged:
            rho[flag_row] = 0.5
        lost_n = np.zeros(len(ntas))
        lost_k = np.zeros(len(ntas))
        for nta, run, gap in runs:
            G, G1, Gk = [], [], []
            m = Tmax + 1 if gap is None else gap + 1
            hr = max(hj[code[nta]], 1e-6)
            for i in run:
                kw = (omega[c] * np.where(zero[c] == zero[i], 1.0, 0.15)
                      * np.where(boro[c] == boro[i], 1.0, 0.35)
                      * (np.exp(-0.5 * ((lm[c] - lm[i]) / 0.18) ** 2)
                         + 1e-3))
                # donors rescaled to the block face's own mean, split between
                # the two neighbouring integers
                tt = np.clip(T[c] * mu[i] / mu[c], 1.0, Tmax)
                fl = np.minimum(tt.astype(int), Tmax - 1)
                fT = (np.bincount(fl, kw * (fl + 1 - tt), Tmax + 1)
                      + np.bincount(fl + 1, kw * (tt - fl), Tmax + 1))
                fT /= fT.sum()
                fT = fT + 1e-7 / (1.0 + grid) ** 2
                S = np.cumsum(fT[::-1])[::-1]
                S1 = np.cumsum((phi * fT[:, None])[::-1], axis=0)[::-1]
                a = hr * np.exp((grid - 1) * np.log1p(-hr))
                a[0] = 0.0
                q = 1 - rho[i]
                G.append((q * a * S, rho[i]))
                G1.append((q * a)[:, None] * S1)
                Gk.append(q * a * S * grid)
            if gap is None:                  # number of records unknown
                for l, i in enumerate(run):
                    lo = G[l][0].sum()
                    # nothing after it was completed: lost or passed over
                    tot = lo + G[l][1]
                    p_lost[i] = lo / tot
                    M[i] = G1[l].sum(0) / lo
                    lost_k[code[nta]] += Gk[l].sum() / tot
                    lost_n[code[nta]] += p_lost[i]
                continue
            full = []
            for pg, r0 in G:
                q = pg[:m].copy()
                q[0] += r0
                full.append(q)
            L = len(run)
            pre = [np.eye(1, m)[0]]
            for q in full:
                pre.append(polymul(pre[-1], q, m))
            suf = [np.eye(1, m)[0]]
            for q in full[::-1]:
                suf.append(polymul(suf[-1], q, m))
            tot = pre[-1][gap]
            for l, i in enumerate(run):
                rest = polymul(pre[l], suf[L - 1 - l], m)[::-1]
                lo = float(G[l][0][:m] @ rest)
                if tot <= 0 or lo <= 0:
                    p_lost[i] = float(gap > 0)
                    M[i] = size_terms(np.array([max(mu[i], gap / L)]))[0]
                else:
                    p_lost[i] = min(lo / tot, 1.0)
                    M[i] = rest @ G1[l][:m] / lo
                lost_n[code[nta]] += p_lost[i]
    M[comp] = size_terms(T[comp])
    s["p_lost"], s["omega"] = p_lost, omega
    s[["m0", "m1", "m2"]] = M[:, :3]
    s["Vhat"] = np.maximum(M[:, 3] - M[:, 0] ** 2, 0.0)
    info["hazard"] = float(hbar)
    info["lost_sessions"] = float(p_lost[~comp].sum())
    info["passed_over"] = float((1 - p_lost[~comp]).sum())


# --------------------------------------------------------------------------
# prediction of the population
# --------------------------------------------------------------------------
def design(f):
    """Auxiliary variables with known population totals, for every block face,
    and the prior standard deviation of their coefficients in a regression of
    the number of tree records (inf = no shrinkage)."""
    x = f["trees_2005"].values
    B = spline(x)
    bor = [f["borough"].values == b for b in BOROUGHS]
    bor = [b * 1.0 for b in bor if b.any()]
    mean = f.groupby("nta")["trees_2005"].transform("mean").values
    cent = f.groupby("borough")["trees_2005"].transform("mean").values
    cols = (bor + [B[:, 1], x] + [B[:, 3], B[:, 4], B[:, 5]]
            + [np.log1p(mean) - np.log1p(cent)]
            + [b * B[:, 1] for b in bor] + [b * x for b in bor]
            + [b * B[:, 3] for b in bor] + [b * B[:, 4] for b in bor])
    k = len(bor)
    sd = [np.inf] * (k + 2) + [0.3, 0.2, 0.2] + [2.0] + [1.0] * k + [0.15] * 3 * k
    return np.column_stack(cols), np.array(sd)


def survey_weights(X, z, s2, p, rows, nta, dom, D, pi, sd):
    """Weights g, one column per domain, with total = sum(g * y).

    1. Within a selected neighbourhood the visited block faces are expanded to
       all its block faces with a level + slope model (free level, shrunken
       slope): without a slope this is the usual N/n expansion.
    2. Each neighbourhood is expanded with 1 / (its stage 1 probability).
    3. The weights are calibrated to the known totals of X (GREG), exactly for
       the columns with sd = inf and with a ridge penalty for the others."""
    n = len(rows)
    w, base = np.zeros(n), np.zeros(n)
    Df = D.copy()
    Df[0, 0] = 1e4 * D[0, 0]
    groups = pd.Series(np.arange(n)).groupby(nta[rows]).indices
    frame = pd.Series(np.arange(len(X))).groupby(nta).indices
    for a, i in groups.items():
        r, u = rows[i], frame[a]
        Z = np.column_stack([np.ones(len(i)), z[r]])
        V = Z @ Df @ Z.T + np.diag(s2[r] / np.maximum(p[i], 1e-3))
        M = np.array([len(u), z[u].sum()])
        base[i] = len(u) / p[i].sum() / pi[r[0]]
        w[i] = np.linalg.solve(V, Z @ (Df @ M)) / pi[r[0]]
    Xr = X[rows]
    W = base * p / s2[rows]
    ridge = np.average(base, weights=p) / sd ** 2
    A = np.linalg.inv((Xr * W[:, None]).T @ Xr + np.diag(ridge + 1e-9))
    g = np.zeros((n, dom.shape[1]))
    for k in range(dom.shape[1]):
        d = w * dom[rows, k]
        gap = (X * dom[:, [k]]).sum(0) - Xr.T @ d
        g[:, k] = d + W * (Xr @ (A @ gap))
    return g


def variance(y, g, k, ctx, lost_var, corr, share):
    """Prediction variance of sum(g*y) for domain k."""
    rows, X, z, nta, p, dom, bor = (ctx[a] for a in
                                    ("rows", "X", "z", "nta", "p", "dom", "bor"))
    D0 = dom[:, k] > 0
    m = X @ wls(X[rows], y, p / ctx["s2"][rows], 1 / ctx["sd"] ** 2)
    r = y - m[rows]
    done = ctx["done"]
    # block variance as a function of the working variance, by borough
    s2 = np.zeros(len(X))
    s0 = ctx["s2"]
    nr = pd.Series(np.where(done, 1.0, 0.0)).groupby(nta[rows])
    nd = nr.transform("sum").values
    rm = (pd.Series(np.where(done, r, 0.0)).groupby(nta[rows])
          .transform("sum").values / np.maximum(nd, 1))
    e2 = (r - rm) ** 2 * nd / np.maximum(nd - 1, 1)
    for b in np.unique(bor):
        i = done & (bor[rows] == b)
        a = bor == b
        if i.sum() < 20:
            i = done
        lo, hi = np.quantile(s0[rows][i], [0.0, 1.0])
        Q = np.column_stack([np.ones(i.sum()), s0[rows][i]])
        co = wls(Q, e2[i], 1 / s0[rows][i] ** 2)
        v = co[0] + co[1] * s0[a]
        flat = np.sum(e2[i]) / np.sum(s0[rows][i]) * s0[a]
        s2[a] = np.maximum(v, 0.25 * flat)
    # neighbourhood components, method of moments on level + slope
    zz = z
    grp = pd.Series(np.arange(len(rows))).groupby(nta[rows]).indices
    est = {}
    for a, i in grp.items():
        i = i[done[i]]
        if len(i) < 5:
            continue
        w = 1 / s2[rows[i]]
        u = np.sum(w * r[i]) / w.sum()
        zb = np.sum(w * zz[rows[i]]) / w.sum()
        est[a] = (u ** 2 - 1 / w.sum(), 1 + 2 * corr * ctx["q"] * zb + (ctx["q"] * zb) ** 2,
                  bor[rows[i[0]]], 1 / w.sum())
    E = pd.DataFrame(est.values(), columns=["u2", "c", "b", "v"])
    tau_all = max(E["u2"].mean() / E["c"].mean(), 0.0)
    tau = {}
    for b in np.unique(bor):
        q = E[E["b"] == b]
        nb, k0 = len(q), 4.0
        nf = len(q) / max(len(q) - 1.5, 1)
        tb = max(q["u2"].mean() / q["c"].mean() * nf, 0.0) if nb else tau_all
        tau[b] = (nb * tb + k0 * tau_all) / (nb + k0)
    V = 0.0
    G = np.zeros(len(X))
    G[rows] = g[:, k]
    diff = G - dom[:, k]
    A = pd.DataFrame({"a": diff, "b": diff * zz, "n": nta, "bor": bor})[
        np.ones(len(X), bool)].groupby("n").agg(
            a=("a", "sum"), b=("b", "sum"), bor=("bor", "first"))
    tj = A["bor"].map(tau).values
    V += np.sum(tj * (A["a"].values ** 2 + (ctx["q"] * A["b"].values) ** 2
                      + 2 * corr * ctx["q"] * A["a"].values * A["b"].values))
    unobs = np.ones(len(X))
    unobs[rows[done]] = 0.0
    lost = np.zeros(len(X), bool)
    lost[rows[~done]] = True
    vis = np.zeros(len(X), bool)
    vis[rows[done]] = True
    V += np.sum(diff[vis] ** 2 * s2[vis])
    # the composition of the lost sessions is borrowed from completed ones
    Vc = 0.0
    if share:
        Vc = np.sum(G[vis] ** 2 * ((1 + ctx["phi"]) ** 2 - 1) * s2[vis])
    V += Vc
    V += np.sum(s2[D0 & ~vis & ~lost])
    Vl = np.sum(G[lost] ** 2 * np.maximum(s2[lost], lost_var))
    V += Vl
    # design-based form: neighbourhood totals of the weighted residuals
    pi = ctx["pi"]
    nt = nta[rows]
    Gj = np.bincount(nt, g[:, k] * r, nta.max() + 1)
    pj = np.ones(nta.max() + 1)
    pj[nta] = pi
    bj = np.zeros(nta.max() + 1, int)
    bj[nta] = bor
    use = np.bincount(nt, minlength=nta.max() + 1) > 0
    V2 = Vl + Vc
    for b in np.unique(bor):
        q = use & (bj == b) & (pj < 1)
        if q.sum() > 2:
            V2 += q.sum() / (q.sum() - 1.5) * np.sum((1 - pj[q]) * Gj[q] ** 2)
    i = done & (dom[rows, k] > 0)
    gi = g[i, k]
    V2 += np.sum(pi[rows[i]] * np.maximum(gi * (gi - 1 / pi[rows[i]]), 0)
                 * s2[rows[i]])
    return max(V, V2)


def analyse(f, s, t, info=None):
    info = {} if info is None else info
    t = remove_double_uploads(t, info)
    s = s.copy()
    s["done"] = s["disposition"].values == "completed"
    s.loc[s["block_id"].isin(t["block_id"].unique()), "done"] = True
    t["nta"] = t["block_id"].map(s.set_index("block_id")["nta"])
    t = t[t["nta"].notna()].reset_index(drop=True)
    find_stage1(f, s, info)
    draw_diagnostic(f, s, info)
    t["dbh"] = find_units(t, info)
    t["wr"] = rating_weights(t, info)
    t["rn"] = t["tree_id"] % 10000

    live = (t["status"] == "Alive").values
    ok = live & (t["dbh"].values >= 1) & (t["dbh"].values <= 60)
    info["diameter_errors"] = int((live & ~ok).sum())
    poor = (t["condition"] == "Poor").values & live
    wr = t["wr"].values
    Y = pd.DataFrame({
        "T": 1.0, "live": live * 1.0, "dead": ~live * 1.0,
        "dsum": np.where(ok, t["dbh"], 0.0), "dn": ok * 1.0,
        "large": (ok & (t["dbh"].values >= 24)) * 1.0,
        "poor": np.where(poor, wr, 0.0),
        "plane": (live & (t["species"] == "Platanus x acerifolia")) * 1.0,
        "oak": (live & t["species"].str.startswith("Quercus")) * 1.0,
        "sub": np.where(poor, wr * np.maximum(wr - 1, 0), 0.0)})
    names = list(Y.columns)
    Y = Y.groupby(t["block_id"].values).sum()
    rn = t.groupby("block_id")["rn"].agg(rn_min="min", rn_max="max")
    s = s.merge(Y, left_on="block_id", right_index=True, how="left")
    s = s.merge(rn, left_on="block_id", right_index=True, how="left")
    s[names] = s[names].fillna(0.0)
    s = s.sort_values(["nta", "block_id"]).reset_index(drop=True)
    resolve_sessions(s, info)

    # composition of the lost sessions
    done = s["done"].values
    Ym = s[names].values.astype(float)
    if (~done).any():
        # Given its number of records, whether a session was lost says nothing
        # about its composition: per-record shares from the completed ones.
        n = s["m0"].values
        xs = s["trees_2005"].values
        S = np.column_stack([s[["m0", "m1", "m2"]].values,
                             np.log1p(xs) * n, (xs == 0) * n])
        fit = done & (n > 0)
        cf = wls(S[fit], Ym[fit], 1 / n[fit])
        lo = 0.2 * Ym[fit].sum(0) / n[fit].sum()
        pred = np.maximum(S @ cf, lo * n[:, None])
        grp = pd.factorize(s["nta"])[0]
        ng = grp.max() + 1
        ob = np.stack([np.bincount(grp, Ym[:, j] * fit, ng)
                       for j in range(Ym.shape[1])], 1)
        ex = np.stack([np.bincount(grp, pred[:, j] * fit, ng)
                       for j in range(Ym.shape[1])], 1)
        add = 25.0 * Ym[fit].sum(0) / n[fit].sum()
        theta = (ob + add + 1e-12) / (ex + add + 1e-12)
        Ym[~done] = (pred * theta[grp])[~done]
        Ym[~done, 0] = n[~done]
    s["p"] = np.where(done, 1.0, s["p_lost"].values)
    v = s[s["p"] > 1e-3]
    Ym = Ym[s["p"].values > 1e-3]
    C = {a: Ym[:, i] for i, a in enumerate(names)}

    pos = pd.Series(np.arange(len(f)), index=f["block_id"].values)
    rows = pos[v["block_id"].values].values
    X, sd = design(f)
    x = f["trees_2005"].values
    p = v["p"].values
    m0 = spline(x) @ wls(spline(x[rows]), C["T"], p / (4 + x[rows]))
    m0 = np.maximum(m0, 1.0)
    mb = np.average(m0[rows], weights=p)
    z = (m0 - mb) / mb
    s2 = np.maximum(VAR_A + VAR_B * m0, 6.0)
    D = mb ** 2 * np.array([[REL_U ** 2, CORR * REL_U * REL_V],
                            [CORR * REL_U * REL_V, REL_V ** 2]])
    bor, nta = pd.factorize(f["borough"])[0], pd.factorize(f["nta"])[0]
    dom = np.column_stack([np.ones(len(f)),
                           f["borough"].values == "Manhattan"]) * 1.0
    pi = f["nta"].map(info["pi"]).values
    g = survey_weights(X, z, s2, p, rows, nta, dom, D, pi, sd)
    isd = v["done"].values
    phi = np.sum((p * C["T"])[~isd]) / np.sum(C["T"][isd])
    ctx = dict(rows=rows, X=X, sd=sd, z=z, nta=nta, p=p, dom=dom, bor=bor, s2=s2,
               done=v["done"].values, q=REL_V / REL_U, pi=pi, phi=phi)
    tot = {a: float(g[:, 0] @ C[a]) for a in names}
    tot["man"] = float(g[:, 1] @ C["live"])
    That, Vh = v["m0"].values, v["Vhat"].values
    lostm = ~v["done"].values

    def se(y, k=0, corr=0.75):
        c = np.divide(y[lostm], That[lostm], out=np.zeros(lostm.sum()),
                      where=That[lostm] > 0)
        lv = np.zeros(len(f))
        lv[rows[lostm]] = c ** 2 * Vh[lostm]
        return variance(y, g, k, ctx, lv[np.isin(np.arange(len(f)),
                                                 rows[lostm])], corr, corr > 0.5) ** 0.5

    res = {}
    res["live_trees"] = (tot["live"], se(C["live"], 0, 0.1), 1)
    res["dead_and_stumps"] = (tot["dead"], se(C["dead"]), 1)
    R = tot["dsum"] / tot["dn"]
    res["mean_dbh_in"] = (R, se(C["dsum"] - R * C["dn"]) / tot["dn"], 1)
    res["large_trees"] = (tot["large"], se(C["large"]), 1)
    R = tot["poor"] / tot["live"]
    extra = float(np.sum((2 * g[:, 0] - 1) * C["sub"]))
    res["poor_condition_pct"] = (
        100 * R, 100 * np.hypot(se(C["poor"] - R * C["live"]),
                                np.sqrt(max(extra, 0))) / tot["live"], 1)
    res["planetree_live"] = (tot["plane"], se(C["plane"]), 1)
    res["manhattan_live"] = (tot["man"], se(C["live"], 1, 0.1), 0)
    R = tot["oak"] / tot["live"]
    res["oak_pct"] = (100 * R, 100 * se(C["oak"] - R * C["live"])
                      / tot["live"], 1)
    info["weight_range"] = (float(g[:, 0].min()), float(g[:, 0].max()))
    return res, info


def intervals(res):
    """Normal intervals on the log scale (all quantities are positive)."""
    out = {}
    for q in QUANTITIES:
        e, se, city = res[q]
        tq = stats.t.ppf(0.975, 60 if city else 25)
        r = min(tq * se / e, 1.5)
        out[q] = (e, e * np.exp(-r), e * np.exp(r))
    return out


def write(out, path):
    with open(path, "w", encoding="utf-8", newline="\n") as h:
        h.write("quantity,estimate,ci_low,ci_high\n")
        for q in QUANTITIES:
            h.write("%s,%.6f,%.6f,%.6f\n" % ((q,) + tuple(out[q])))


def fallback(path_in):
    """Crude ratio estimates, used only if the analysis itself fails."""
    f, s, t = read_season(path_in)
    t = t.drop_duplicates(["block_id", "tree_id"])
    live = t["status"] == "Alive"
    d = t["dbh_in"]
    ok = live & d.between(1, 60)
    done = s[s["disposition"] == "completed"]
    up = len(f) / max(len(done), 1)
    man = set(f.loc[f["borough"] == "Manhattan", "block_id"])
    upm = len(man) / max(done["block_id"].isin(man).sum(), 1)
    small = live & (t["condition"] != "") & (d < 18)
    e = {"live_trees": up * live.sum(), "dead_and_stumps": up * (~live).sum(),
         "mean_dbh_in": d[ok].mean(), "large_trees": up * (ok & (d >= 24)).sum(),
         "poor_condition_pct": 100 * (t["condition"][small] == "Poor").mean(),
         "planetree_live":
             up * (live & (t["species"] == "Platanus x acerifolia")).sum(),
         "manhattan_live": upm * (live & t["block_id"].isin(man)).sum(),
         "oak_pct": 100 * t["species"][live].str.startswith("Quercus").mean()}
    return {q: (float(v), 0.85 * float(v), 1.15 * float(v))
            for q, v in e.items()}


def main(argv):
    try:
        f, s, t = read_season(argv[1])
        res, info = analyse(f, s, t)
        out = intervals(res)
        if not all(np.isfinite(out[q]).all() and out[q][0] > 0
                   for q in QUANTITIES):
            raise ValueError("no usable estimate")
    except Exception as err:                 # a crude row beats no row
        print("analysis failed, crude estimates written:", repr(err))
        out, info, res = fallback(argv[1]), {}, {}
    write(out, argv[2])
    for q in res:
        print("%-20s %14.4f  se %10.4f" % (q, res[q][0], res[q][1]))
    for k, v in info.items():
        if k != "pi":
            print(k, v)


if __name__ == "__main__":
    main(sys.argv)
