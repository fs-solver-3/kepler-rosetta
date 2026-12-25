#!/usr/bin/env python3
"""Street-tree sample inventory: one season's files -> eight estimates with 95% CIs.

usage: python3 estimate.py SEASON_DIR OUT_CSV      (see METHODS.md)
A short diagnostic of the season is printed on stderr.
"""
import os
import sys
import numpy as np
import pandas as pd
from scipy import stats

NSEL = {"Manhattan": 16, "Bronx": 20, "Brooklyn": 28, "Queens": 32, "Staten Island": 12}
VARS = ["live", "dead", "nd", "sd", "large", "plane", "oak", "poor"]
QUANT = ["live_trees", "dead_and_stumps", "mean_dbh_in", "large_trees",
         "poor_condition_pct", "planetree_live", "manhattan_live", "oak_pct"]
FACTOR = {"in": 1.0, "circ": np.pi, "cm": 2.54}
OWN = 25.0        # weight of a donor of the same neighbourhood relative to the rest of the borough
# widening of the standard errors, set from simulated seasons (METHODS.md)
WIDEN = {"live": 1.0, "dead": 1.08, "sd": 1.08, "large": 1.12, "poor": 1.08, "plane": 1.12, "oak": 1.08}
SHAPE = 0.3       # sd between neighbourhoods of the exponent of the trees_2005 curve
NPRIOR = 200       # weight, in block faces, of the all-borough curve in a borough's curve
BW = 0.6          # donor bandwidth on the sqrt(trees_2005) scale


def log(*a):
    print(*a, file=sys.stderr)


# ------------------------------------------------------------------ stage 1
def pps(size, n):
    """Certainty flags, inclusion probabilities, cumulated sizes and step."""
    z = np.asarray(size, float)
    cert = np.zeros(len(z), bool)
    r = min(n, len(z))
    while r > 0:
        new = ~cert & (z >= z[~cert].sum() / r)
        if not new.any():
            break
        cert |= new
        r = n - cert.sum()
    pi = np.ones(len(z))
    if (~cert).any():
        pi[~cert] = max(r, 0) * z[~cert] / z[~cert].sum()
    return cert, pi, max(int(r), 0)


def start_share(size, n, chosen):
    """Share of the random starts that give exactly the observed selection."""
    cert, pi, r = pps(size, n)
    if not chosen[cert].all() or chosen.sum() != cert.sum() + r:
        return 0.0
    if r == 0:
        return 1.0
    hi = np.cumsum(pi[~cert])                      # in units of the step
    cuts = np.unique(np.concatenate([[0.0, 1.0], hi % 1.0]))
    mid, wid = (cuts[1:] + cuts[:-1]) / 2, np.diff(cuts)
    want = chosen[~cert]
    share = 0.0
    for m, w in zip(mid, wid):
        got = np.zeros(len(want), bool)
        got[np.minimum(np.searchsorted(hi, m + np.arange(r), side="right"), len(want) - 1)] = True
        if (got == want).all():
            share += w
    return share


# ------------------------------------------------------------------ tree records
def convert(v, unit):
    return v if unit == "in" else np.rint(v / FACTOR[unit])


def detect_units(tr):
    """Unit of the diameter entries, neighbourhood by neighbourhood."""
    alive = (tr.status == "Alive").values
    rated = alive & (tr.condition != "").values
    v = tr.dbh.values
    groups = {a: np.asarray(ix) for a, ix in tr.groupby("nta").indices.items()}
    # evidence 1: every live tree of 18-60 in is rated, the others at 1/5 - 1/8
    ev = {}
    for a, ix in groups.items():
        ix = ix[alive[ix]]
        for u in FACTOR:
            d = convert(v[ix], u)
            p = np.where((d >= 18) & (d <= 60), 0.995, 0.17)
            ev[a, u] = np.where(rated[ix], np.log(p), np.log(1 - p)).sum()
    unit = {a: max(FACTOR, key=lambda u: ev[a, u]) for a in groups}
    # evidence 2: distribution of the entries, including the values that a
    # converted whole-inch diameter cannot take
    for _ in range(2):
        d = np.concatenate([convert(v[ix], unit[a]) for a, ix in groups.items()])
        d = d[(d >= 1) & (d <= 60)].astype(int)
        h = np.bincount(d, minlength=61)[:61] + 0.5
        h[0] = 0
        h = h / h.sum()
        pm = {}
        for u, k in FACTOR.items():
            q = np.zeros(200)
            np.add.at(q, np.rint(np.arange(61) * k).astype(int), h)
            sm = np.convolve(q, [.25, .5, .25], "same")
            pm[u] = np.log(0.97 * q + 0.02 * sm + 0.01 / 200)
        new = {}
        for a, ix in groups.items():
            w = v[ix]
            w = w[(w >= 1) & (w < 200)].astype(int)
            sc = {u: ev[a, u] + 0.5 * pm[u][w].sum() for u in FACTOR}
            new[a] = max(sc, key=sc.get)
        unit = new
    return unit


def rating_interval(other_rated):
    """5, 6 or 8 from the spacing of the rated trees in the list of other trees."""
    pos = np.flatnonzero(other_rated)
    if len(pos) < 2:
        return 5.0, 0.0
    gap = np.diff(pos)
    best = max((5, 6, 8), key=lambda k: (gap == k).sum())
    return float(best), float((gap == best).mean())


# ------------------------------------------------------------------ sessions
def runs_of_missing(sb):
    """Runs of consecutive not_completed block faces and the running numbers
    missing between the neighbouring completed ones (None: end of the list)."""
    out = {}
    for a, g in sb.groupby("nta", sort=False):
        runs, cur, nxt = [], [], 1
        for i, done, lo, hi in zip(g.index, g.done, g.lo, g.hi):
            if not done:
                cur.append(i)
            elif lo == lo:
                if cur:
                    runs.append((cur, int(max(lo - nxt, 0))))
                cur, nxt = [], hi + 1
        if cur:
            runs.append((cur, None))
        out[a] = runs
    return out


def resolve_runs(run, G, ppass, pmf):
    """Posterior of each block face of a run: passed over (index 0) or lost at
    running number k (index k), given that the run used up G numbers."""
    m = len(run)
    if G is None:
        P = np.concatenate([ppass[:, None], (1 - ppass)[:, None] * pmf], axis=1)
        return P / P.sum(1, keepdims=True)
    K = G + 1
    L = np.zeros((m, K))
    L[:, 0] = ppass
    c = min(K - 1, pmf.shape[1])
    L[:, 1:c + 1] = (1 - ppass)[:, None] * pmf[:, :c]
    fw = np.zeros((m + 1, K)); fw[0, 0] = 1
    bw = np.zeros((m + 1, K)); bw[m, 0] = 1
    for i in range(m):
        fw[i + 1] = np.convolve(fw[i], L[i])[:K]
    for i in range(m - 1, -1, -1):
        bw[i] = np.convolve(bw[i + 1], L[i])[:K]
    P = np.zeros((m, K))
    for i in range(m):
        rest = np.convolve(fw[i], bw[i + 1])[:K]
        P[i] = L[i] * rest[::-1]
        s = P[i].sum()
        P[i] = P[i] / s if s > 0 else np.eye(K)[0]
    return P


# ------------------------------------------------------------------ main
def basis(x):
    x = np.asarray(x, float)
    return np.column_stack([x == 0, np.minimum(x, 12), np.maximum(x - 12, 0)])


def fit_curve(Y, X, w, gi, aw, prior=None):
    """y = (neighbourhood level) x (curve in trees_2005), alternating weighted
    fits with variance proportional to the mean.  The curve has the scale of
    the borough.  prior = (coef, information matrices per block face, mean) of
    the all-borough curve, given the weight of NPRIOR block faces."""
    ns, nv = len(aw), Y.shape[1]

    def gsum(M):
        return np.column_stack([np.bincount(gi, w * M[:, j], ns) for j in range(M.shape[1])])
    sY, W = gsum(Y), np.bincount(gi, w, ns)
    ybar = (aw[:, None] * sY).sum(0) / (aw * W).sum()
    floor = np.maximum(0.1 * ybar, 1e-6)
    mu = np.tile(np.maximum(ybar, 1e-6), (len(Y), 1))
    coef, Hs = np.zeros((4, nv)), np.zeros((nv, 4, 4))
    Hf = np.zeros((nv, 4, 4))
    for _ in range(8):
        rho = sY / gsum(mu)
        rho = rho / ((aw * W) @ rho / (aw * W).sum()).clip(1e-9)
        for v in range(nv):
            c = rho[gi, v]
            cc = np.maximum(c, 0.05)
            q = w / mu[:, v]
            H = (X * (q * cc)[:, None]).T @ X
            Hs[v] = H
            r = X.T @ (q * (Y[:, v] - (c - cc) * mu[:, v]))
            H = H + 1e-9 * np.trace(H) * np.eye(4)
            if prior is not None:
                c0, H0, m0 = prior
                sc = max(ybar[v], 1e-6) / m0[v]
                Hp = NPRIOR * H0[v] / sc
                H, r = H + Hp, r + Hp @ (c0[:, v] * sc)
            Hf[v] = H
            coef[:, v] = np.linalg.solve(H, r)
        mu = np.maximum(X @ coef, floor)
    if prior is not None:
        return mu, coef, Hf
    return mu, coef, Hs / w.sum(), np.maximum(ybar, 1e-6)


def analyse(frame, samp, trees):
    info = {}
    frame = frame.drop_duplicates("block_id").copy()
    frame["x"] = pd.to_numeric(frame.trees_2005, errors="coerce").fillna(0).astype(float)
    sb = samp.drop_duplicates("block_id")[["block_id", "disposition"]].merge(
        frame[["block_id", "borough", "nta", "x"]], on="block_id")
    sb = sb.sort_values(["nta", "block_id"]).reset_index(drop=True)
    sb["done"] = sb.disposition.astype(str).str.strip().str.lower().eq("completed")

    # --- tree records: duplicates, units, rating interval
    tr = trees.copy()
    for c in ("status", "species", "condition"):
        tr[c] = tr[c].fillna("").astype(str).str.strip()
    n0 = len(tr)
    tr["_r"] = tr.condition == ""
    tr = tr.sort_values(["block_id", "tree_id", "_r"], kind="stable").drop_duplicates(["block_id", "tree_id"])
    info["repeated records removed"] = n0 - len(tr)
    tr = tr.merge(sb[["block_id", "nta"]], on="block_id").reset_index(drop=True)
    tr = tr.sort_values(["block_id", "tree_id"], kind="stable").reset_index(drop=True)
    tr["dbh"] = pd.to_numeric(tr.dbh_in, errors="coerce").fillna(0).astype(float)
    unit = detect_units(tr)
    info["units"] = {a: u for a, u in unit.items() if u != "in"}
    un = tr.nta.map(unit).values
    d = tr.dbh.values.copy()
    for u in ("circ", "cm"):
        d[un == u] = convert(d[un == u], u)
    alive = (tr.status == "Alive").values
    ok = alive & (d >= 1) & (d <= 60)
    info["live trees with unusable diameter"] = int((alive & ~ok).sum())
    must = ok & (d >= 18)
    rated = alive & (tr.condition != "").values
    other = alive & ~must
    k, agree = rating_interval(rated[other])
    kw = other.sum() / max(rated[other].sum(), 1)
    info["rating interval"] = (k, "share of spacings %.4f" % agree, "weight %.3f" % kw,
                               "share of 18-60 in rated %.4f" % (rated[must].mean() if must.any() else 1))
    kb = must.sum() / max((must & rated).sum(), 1)
    poor = (tr.condition == "Poor").values & alive
    Y = pd.DataFrame({
        "block_id": tr.block_id, "n": 1.0, "live": alive * 1.0, "dead": (~alive) * 1.0,
        "nd": ok * 1.0, "sd": np.where(ok, d, 0.0), "large": (ok & (d >= 24)) * 1.0,
        "plane": (alive & (tr.species == "Platanus x acerifolia").values) * 1.0,
        "oak": (alive & tr.species.str.startswith("Quercus").values) * 1.0,
        "poor": poor * np.where(must, kb, kw)}).groupby("block_id").sum()
    run = pd.to_numeric(tr.tree_id) % 10000
    Y["lo"] = run.groupby(tr.block_id).min()
    Y["hi"] = run.groupby(tr.block_id).max()
    sb = sb.join(Y, on="block_id")
    sb.loc[sb.done, ["n"] + VARS] = sb.loc[sb.done, ["n"] + VARS].fillna(0.0)

    # --- block faces without an inventory: lost or passed over
    runs = runs_of_missing(sb)
    ntas = sorted(sb.nta.unique())
    done = sb.done.values
    x = sb.x.values
    n = np.where(done, sb.n.fillna(0).values, 0)
    KM = int(max(n.max(), max([G or 0 for r in runs.values() for _, G in r] + [1]))) + 1
    D = {a: sum(len(r) for r, G in runs[a] if G) for a in ntas}
    recs = sb.groupby("nta").n.sum()
    R = {a: recs[a] + sum(G or 0 for _, G in runs[a]) for a in ntas}
    don = np.flatnonzero(done)
    sx = np.sqrt(x)
    boro, nta = sb.borough.values, sb.nta.values
    ppass = np.full(len(sb), 1e-6)
    zero = {a: sum(len(r) for r, G in runs[a] if G == 0) for a in ntas}
    anypass = sum(zero.values()) > 0
    med = sb.groupby("nta").x.transform("median").values
    miss = [(a, np.array(r), G) for a in ntas for r, G in runs[a]]
    Ey = sb[VARS].fillna(0.0).values.copy()
    wt = done.astype(float)                 # probability that the block face counts as sampled
    bdon = {b: don[boro[don] == b] for b in np.unique(boro)}
    kern, omega = {}, {}
    for a, r, G in miss:
        dq = bdon[boro[r[0]]]
        for i in r:                                 # kernel in trees_2005 and neighbourhood
            kern[i] = (np.exp(-0.5 * ((sx[dq] - sx[i]) / BW) ** 2) + 1e-6) * np.where(nta[dq] == a, OWN, 1.0)
    for it in range(5 if miss else 0):
        # freezing hazard per record, shrunk to the season's mean
        p0 = sum(D.values()) / max(sum(R.values()), 1)
        r_ = np.array([R[a] for a in ntas], float)
        d_ = np.array([D[a] for a in ntas], float)
        ex = p0 * r_
        disp = max(((d_ - ex) ** 2 - ex).sum() / max((ex ** 2).sum(), 1e-9), 1e-3)
        a0 = 1 / disp                                   # gamma-Poisson shape
        haz = {a: min((D[a] + a0) / (R[a] + a0 / max(p0, 1e-9)), 0.3) for a in ntas}
        hz = np.array([haz[a] for a in nta])
        undo = (1 - hz) ** (-n)                          # undo the loss of the long sessions
        for a, r, G in miss:
            dq = bdon[boro[r[0]]]
            nd_ = n[dq].astype(int)
            wd, S = [], np.zeros((len(r), KM))
            for j, i in enumerate(r):
                w = kern[i] * undo[dq]
                w = w / w.sum()
                wd.append(w)
                c = np.bincount(nd_, weights=w, minlength=KM + 1)
                S[j] = np.cumsum(c[::-1])[::-1][1:KM + 1]     # P(N >= k), k = 1..KM
            S = np.maximum(S, 1e-9)
            h = haz[a]
            pmf = h * (1 - h) ** np.arange(KM) * S
            P = resolve_runs(r, G, ppass[r], pmf)
            for j, i in enumerate(r):
                pl = 1 - P[j, 0]
                wt[i] = pl
                kk = P[j, 1:]
                if pl > 0 and it == 4:
                    # E[y | N >= k]: complete donors with at least k records
                    u = np.zeros(KM + 1)
                    m_ = min(len(kk), KM)
                    u[1:m_ + 1] = kk[:m_] / pl
                    u[1:] = np.where(S[j] > 1e-9, u[1:] / S[j], 0)
                    ww = wd[j] * np.cumsum(u)[nd_]
                    far = kk[:m_][S[j][:m_] <= 1e-9].sum() / pl
                    val = ww @ Ey[dq]
                    if far > 0:                  # longer than every complete block face:
                        # the longest donors, scaled up to the numbers used
                        top_ = np.argsort(-nd_, kind="stable")[:10]
                        g_ = wd[j][top_] / wd[j][top_].sum()
                        kbar = (kk[:m_] * np.arange(1, m_ + 1))[S[j][:m_] <= 1e-9].sum() / pl / far
                        val = val + far * (g_ @ Ey[dq][top_]) * max(kbar / (g_ @ nd_[top_]), 1.0)
                    omega[i] = (dq, ww / max(ww.sum() + far, 1e-12))
                    Ey[i] = val / max(ww.sum() + far, 1e-12)
        for a in ntas:                              # pass-over rate above / below the median
            ix = np.flatnonzero(nta == a)
            D[a] = wt[ix][~done[ix]].sum()
            if not anypass:
                continue
            top = x[ix] > med[ix]
            for s in (top, ~top):
                q = ix[s]
                np_ = (1 - wt[q]).sum()
                ppass[q] = min((np_ + 1e-3) / (len(q) + 1.0), 0.95) if zero[a] else 1e-3
    info["not completed"] = int((~done).sum())
    info["judged lost"] = round(float(wt[~done].sum()), 1)
    info["judged passed over"] = round(float((1 - wt[~done]).sum()), 1)
    info["neighbourhoods with skipped blocks"] = [a for a in ntas if zero[a]]

    # --- selection of the block faces on trees_2005
    zs = []
    for a in ntas:
        F = frame.x[frame.nta == a].values
        m = (nta == a).sum()
        if len(F) > m and F.std() > 0:
            rk = stats.rankdata(F)
            r1 = pd.Series(rk, index=frame.block_id[frame.nta == a]).reindex(sb.block_id[nta == a]).mean()
            zs.append((r1 - rk.mean()) / (rk.std(ddof=1) * np.sqrt((1 / m - 1 / len(F)))))
    zs = np.array(zs)
    info["stage 2 rank z"] = "mean %.2f sd %.2f, below -3: %d of %d" % (zs.mean(), zs.std(), (zs < -3).sum(), len(zs))

    # --- stage 1 sizes
    A = frame.groupby(["borough", "nta"]).agg(N=("block_id", "size"), T=("x", "sum")).reset_index()
    A = A.sort_values(["borough", "nta"]).reset_index(drop=True)
    chosen = A.nta.isin(ntas).values
    ll = {"T": 0.0, "N": 0.0}
    tab = {}
    for c in ll:
        for b, g in A.groupby("borough"):
            nb = NSEL.get(b, int(chosen[g.index].sum()))
            sh = start_share(g[c].values, nb, chosen[g.index])
            tab[b, c] = round(sh, 5)
            ll[c] += np.log(max(sh, 1e-9))
    size = "N" if ll["N"] > ll["T"] else "T"
    info["stage 1 size"] = ("number of block faces" if size == "N" else "trees_2005", tab)

    # --- estimation, borough by borough
    nv = len(VARS)
    tot, V = {}, {}
    dfs = []
    B = basis(x)
    fx = basis(frame.x.values)
    fpos = frame.groupby("nta").indices
    sset = pd.Series(wt, index=sb.block_id)
    sm = np.flatnonzero(wt > 0)
    lab = {a: i for i, a in enumerate(ntas)}
    gl = np.array([lab[a] for a in nta[sm]])
    _, c0, H0, m0 = fit_curve(Ey[sm], np.column_stack([np.ones(len(sm)), B[sm]]), wt[sm], gl, np.ones(len(ntas)))
    prior = (c0, H0, m0)
    for b, g in A.groupby("borough"):
        sel = chosen[g.index]
        if not sel.any():
            continue
        nb = NSEL.get(b, int(sel.sum()))
        _, pi, _ = pps(g[size].values, nb)
        pi = np.clip(pi, 1e-3, 1)
        ix = np.flatnonzero((boro == b) & (wt > 0))
        lab = {a: i for i, a in enumerate(g.nta[sel])}
        gi = np.array([lab[a] for a in nta[ix]])
        ns = len(lab)
        w = wt[ix]
        W = np.bincount(gi, w, ns)

        def gsum(M):
            return np.column_stack([np.bincount(gi, w * M[:, j], ns) for j in range(M.shape[1])])
        Yb = Ey[ix]
        X1 = np.column_stack([np.ones(len(ix)), B[ix]])
        N = g.N.values.astype(float)
        pis = pi[sel]
        aw = N[sel] / pis / W                          # expansion weight of a sampled block face
        fidx = np.concatenate([fpos[a] for a in g.nta])
        flab = np.repeat(np.arange(len(g)), [len(fpos[a]) for a in g.nta])
        FX = np.column_stack([np.ones(len(fidx)), fx[fidx]])
        sY = gsum(Yb)
        mu, coef, Hf = fit_curve(Yb, X1, w, gi, aw, prior)
        rho = sY / gsum(mu)
        lev = (rho + 0.3 * (aw * W) @ rho / (aw * W).sum()) / 1.3   # level used in the variances
        res = (Yb - rho[gi] * mu) / np.sqrt(mu * lev[gi])  # standardised residuals
        dn = done[ix]
        hzb = (1 - hz[ix]) ** (-n[ix]) if miss else np.ones(len(ix))
        S_all = (res[dn] * hzb[dn, None]).T @ res[dn] / hzb[dn].sum()
        floor = np.maximum(0.1 * (aw[:, None] * sY).sum(0) / (aw * W).sum(), 1e-6)
        FM = np.maximum(FX @ coef, floor)
        P = np.column_stack([np.bincount(flab, FM[:, v], len(g)) for v in range(nv)])
        # neighbourhood totals: records of the sampled block faces + prediction of the rest
        Mrest = np.maximum(P[sel] - gsum(mu), 0)
        That = sY + rho * Mrest
        # borough: selected neighbourhoods + ratio prediction of the others
        q = 1 / pis - 1
        rest = P[~sel].sum(0)
        if q.sum() > 1e-9 and (~sel).any():
            ratio = (q @ That) / (q @ P[sel])
            gw = rest / (q @ P[sel])                    # calibration of the stage-1 weights
        else:
            ratio, gw = np.ones(nv), np.zeros(nv)
        tot[b] = That.sum(0) + ratio * rest
        # variance: stage 1 (Hajek) + stage 2
        nc = pis < 1 - 1e-9
        E = (That - ratio * P[sel])[nc]
        pn = pis[nc]
        c1 = nc.sum() / max(nc.sum() - 1, 1)
        Z = E / pn[:, None] * np.where(gw > 0, gw, 1)
        V1 = c1 * (Z.T * (1 - pn)) @ Z if nc.any() else np.zeros((nv, nv))
        V2, extra, grad = np.zeros((nv, nv)), np.zeros(nv), np.zeros((nv, 4))
        selpos = np.flatnonzero(sel)
        for a in range(ns):
            m = (gi == a) & dn
            md = m.sum()
            S2 = S_all
            if md > 5:
                own = (res[m] * hzb[m, None]).T @ res[m] / hzb[m].sum() * md / (md - 1)
                S2 = (md * own + 100 * S_all) / (md + 100)
            Ms = (w[m, None] * mu[m]).sum(0)           # curve over the completed block faces
            Mr = np.maximum(P[sel][a] - Ms, 0)
            Ms = np.maximum(Ms, mu.mean(0))
            f1, f2 = Mr * np.sqrt(lev[a] / Ms), np.sqrt(Mr * lev[a])     # error of the level, spread of the rest
            f2[-1] = np.sqrt(P[sel][a][-1] * lev[a][-1])            # the rating is itself a sample
            # neighbourhood departures from the borough curve matter when the
            # sampled block faces are unlike the rest
            f3 = SHAPE * rho[a] * Mr * (np.log(((P[sel][a] - Ms).clip(1e-9) / max(N[sel][a] - md, 1)).clip(1e-9) / (Ms / max(md, 1))))
            wa = (1 + q[a] * gw) * np.sqrt(pis[a])
            V2 += S2 * (np.outer(f1 * wa, f1 * wa) + np.outer(f2 * wa, f2 * wa))
            extra += (f3 * wa) ** 2
            ms_ = gi == a
            xs = (w[ms_, None] * X1[ms_]).sum(0)
            xr = FX[flab == selpos[a]].sum(0) - xs
            grad += (rho[a] * (1 + q[a] * gw))[:, None] * (xr - np.outer(Mrest[a] / (w[ms_, None] * mu[ms_]).sum(0), xs))
        # stage 2 again from the contribution of each completed block face: its own
        # expansion weight and its part in the values given to the lost sessions
        cx_ = (1 + Mrest / gsum(mu)) * (1 + q[:, None] * gw) * np.sqrt(pis)[:, None]
        U, Cs = np.zeros((len(sb), nv)), np.zeros((len(sb), nv))
        U[ix[dn]] = (cx_[gi] * (Yb - rho[gi] * mu))[dn]
        Cs[ix[dn]] = cx_[gi][dn]
        for j in np.flatnonzero(~dn):
            i = ix[j]
            if i not in omega:
                continue
            dq, om = omega[i]
            U[dq] += om[:, None] * cx_[gi[j]] * w[j] * (Ey[dq] - Ey[i])
            Cs[dq] += om[:, None] * cx_[gi[j]] * w[j]
        U = U[don]
        Cs = np.maximum(Cs[don], 1.0)
        f = np.sqrt(1 - 1 / Cs)
        f[:, -1] = 1.0
        V2b = (U * f).T @ (U * f)
        s2a, s2b = np.sqrt(np.diag(V2)), np.sqrt(np.diag(V2b))
        # error of the fitted curve itself, relevant when the sampled block faces
        # are unlike the rest
        for v in range(nv):
            extra[v] += S_all[v, v] * grad[v] @ np.linalg.solve(Hf[v], grad[v])
        up = np.sqrt(np.maximum(s2a, s2b) ** 2 + extra) / np.maximum(s2b, 1e-12)
        V2c = V2b * np.outer(up, up)
        V2 = V2c
        V[b] = V1 + V2
        dfs.append((b, np.diag(V1), max(nc.sum() - 1, 1), np.diag(V2), max(dn.sum() - ns, 1)))

    Tt = sum(tot.values())
    Vt = sum(V.values())
    iv = {v: i for i, v in enumerate(VARS)}
    den = sum(v1 ** 2 / d1 + v2 ** 2 / d2 for _, v1, d1, v2, d2 in dfs)
    df = np.maximum(np.diag(Vt) ** 2 / np.maximum(den, 1e-300), 3)
    out = {}

    def count(name, v, T, VV, dff):
        t, se = T[iv[v]], np.sqrt(max(VV[iv[v], iv[v]], 0))
        h = stats.t.ppf(.975, dff) * se * WIDEN[v]
        cv = h / max(t, 1e-9)
        out[name] = (t, t * np.exp(-cv) if cv < 1 else 0.0, t * np.exp(cv) if cv < 1 else t + 2 * h)

    def share(name, a, c, mult, dff):
        r = Tt[iv[a]] / Tt[iv[c]]
        g = np.zeros(nv)
        g[iv[a]], g[iv[c]] = 1, -r
        h = stats.t.ppf(.975, dff) * WIDEN[a] * np.sqrt(max(g @ Vt @ g, 0)) / Tt[iv[c]] * mult
        out[name] = (r * mult, max(r * mult - h, 0.0), r * mult + h)

    count("live_trees", "live", Tt, Vt, df[iv["live"]])
    count("dead_and_stumps", "dead", Tt, Vt, df[iv["dead"]])
    share("mean_dbh_in", "sd", "nd", 1, df[iv["sd"]])
    count("large_trees", "large", Tt, Vt, df[iv["large"]])
    share("poor_condition_pct", "poor", "live", 100, df[iv["poor"]])
    count("planetree_live", "plane", Tt, Vt, df[iv["plane"]])
    m = [q for q in dfs if q[0] == "Manhattan"]
    if m:
        _, v1, d1, v2, d2 = m[0]
        j = iv["live"]
        dfm = (v1[j] + v2[j]) ** 2 / max(v1[j] ** 2 / d1 + v2[j] ** 2 / d2, 1e-300)
        count("manhattan_live", "live", tot["Manhattan"], V["Manhattan"], max(dfm, 3))
    share("oak_pct", "oak", "live", 100, df[iv["oak"]])
    return out, info


def read(season):
    p = lambda f: os.path.join(season, f)
    return (pd.read_csv(p("frame_blocks.csv")), pd.read_csv(p("sample_blocks.csv")),
            pd.read_csv(p("trees.csv"), dtype={"species": str, "condition": str, "status": str}))


def main():
    out, info = analyse(*read(sys.argv[1]))
    for k, v in info.items():
        log(k + ":", v)
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        f.write("quantity,estimate,ci_low,ci_high\n")
        for q in QUANT:
            e, lo, hi = out[q]
            f.write("%s,%.6f,%.6f,%.6f\n" % (q, e, min(lo, e), max(hi, e)))


if __name__ == "__main__":
    main()
