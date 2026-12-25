#!/usr/bin/env python3
"""Population estimates from one season of the street-tree sample inventory.

usage: python3 estimate.py SEASON_DIR OUTPUT_CSV        (see METHODS.md)
"""
import os
import sys

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "2")

import numpy as np
import pandas as pd
from scipy import stats

N_SELECT = {"Manhattan": 16, "Bronx": 20, "Brooklyn": 28, "Queens": 32,
            "Staten Island": 12}
QUANTITIES = ["live_trees", "dead_and_stumps", "mean_dbh_in", "large_trees",
              "poor_condition_pct", "planetree_live", "manhattan_live",
              "oak_pct"]
UNITS = {"inch": 1.0, "circumference": np.pi, "cm": 2.54}
OTHER_NTA_DONOR = 0.05      # weight of a donor block from another neighbourhood
LOSS_INFLATION = 3.0        # extra variance per share of lost blocks (simulated)
DONOR_BANDWIDTH = 0.4       # kernel bandwidth on sqrt(trees_2005)
# Between-neighbourhood and block variances per borough (planning values from
# season_a, see METHODS.md);
# used only for the width of the intervals.
PLANNING = {      # Bronx, Brooklyn, Manhattan, Queens, Staten Island
    ('within', 'live'): (25.58, 19.62, 31.85, 24.41, 78.65),
    ('between', 'live'): (0.6403, 0.5175, 0.02097, 0.06151, 0.4824),
    ('within', 'dead'): (0.9788, 0.5878, 0.915, 0.7636, 1.003),
    ('between', 'dead'): (0.0008713, 0.0021, 0.0006289, 0.00427, 0.0007584),
    ('within', 'large'): (3.205, 2.95, 0.2908, 3.495, 3.936),
    ('between', 'large'): (0.06939, 0.06435, 0.002741, 0.03672, 0.1108),
    ('within', 'plane'): (6.126, 6.637, 6.064, 7.227, 25.81),
    ('between', 'plane'): (0.003961, 0.005165, 0.005393, 0.08178, 0.01852),
    ('within', 'nd'): (25.56, 19.62, 31.87, 24.54, 78.48),
    ('between', 'nd'): (0.6411, 0.5192, 0.02092, 0.06033, 0.4822),
    ('within', 'sd/nd'): (2203, 1980, 1215, 2762, 4073),
    ('between', 'sd/nd'): (31.87, 56.74, 4.179, 45.74, 89.17),
    ('within', 'poor/live'): (1.422, 1.668, 3.308, 2.243, 3.165),
    ('between', 'poor/live'): (0.0009656, 0.0006488, 0.002056, 0.001835, 0.0005382),
    ('within', 'oak/live'): (4.528, 4.713, 4.448, 4.208, 8.341),
    ('between', 'oak/live'): (0.04407, 0.04013, 0.1605, 0.006081, 0.003825),
}
PRIOR = {((k[0], k[1], b) if k[0] == "within" else (k[1], b)): v
         for k, vals in PLANNING.items() for b, v in zip(sorted(N_SELECT), vals)}
# Multipliers of the standard errors found by simulation (see METHODS.md)
SE_FACTOR = {"live_trees": 1.02, "dead_and_stumps": 1.05, "mean_dbh_in": 1.06,
             "large_trees": 1.08, "poor_condition_pct": 1.03,
             "planetree_live": 1.15, "manhattan_live": 1.03, "oak_pct": 1.03}
DIAG = {}                   # what was found; printed by main()


# --------------------------------------------------------------------------
# reading and cleaning
# --------------------------------------------------------------------------
def read_season(path):
    opt = dict(keep_default_na=False, encoding="utf-8")
    frame = pd.read_csv(os.path.join(path, "frame_blocks.csv"), **opt)
    samp = pd.read_csv(os.path.join(path, "sample_blocks.csv"), **opt)
    trees = pd.read_csv(os.path.join(path, "trees.csv"), **opt)
    frame["trees_2005"] = pd.to_numeric(frame.trees_2005, errors="coerce").fillna(0.0)
    trees["dbh_in"] = pd.to_numeric(trees.dbh_in, errors="coerce").fillna(0.0)
    for c in ("status", "species", "condition"):
        trees[c] = trees[c].astype(str).str.strip()
    samp = samp.drop_duplicates("block_id")
    samp = samp[["block_id", "disposition"]].merge(frame, on="block_id")
    return frame, samp, trees


def drop_double_uploads(trees, samp):
    """Departure 5: the same record identifier occurs twice."""
    n0 = len(trees)
    out = trees.drop_duplicates("tree_id", keep="first")
    out = out.merge(samp[["block_id", "nta", "borough"]], on="block_id")
    out = out.sort_values(["block_id", "tree_id"], kind="stable").reset_index(drop=True)
    DIAG["duplicate_rows"] = n0 - trees.tree_id.nunique()
    DIAG["blocks_uploaded_twice"] = int(
        trees[trees.duplicated("tree_id")].block_id.nunique())
    return out


def find_units(trees):
    """Departures 6 and 7: unit of the diameter entries of each neighbourhood.

    Every live tree of 18-60 in is rated and few of the others are, so the
    entries at which "all rated" begins show the unit.  The set of values that
    whole inches can give after conversion is used as supporting evidence.
    """
    live = trees[(trees.status == "Alive") & (trees.dbh_in > 0)]
    unit = {}
    for nta, g in live.groupby("nta"):
        e = g.dbh_in.to_numpy()
        rated = (g.condition != "").to_numpy()
        ll = {}
        for name, f in UNITS.items():
            d = np.rint(e / f)
            big = (d >= 18) & (d <= 60)
            p = np.where(big, 0.99, 0.17)
            s = np.where(rated, np.log(p), np.log(1 - p)).sum()
            if f > 1:
                on = np.abs(e - d * f) <= 0.5 + 1e-9
                s += np.where(on, 0.5 * np.log(f), np.log(0.2)).sum()
            ll[name] = s
        unit[nta] = max(ll, key=ll.get)
    return unit


def convert_diameters(trees):
    unit = find_units(trees)
    f = trees.nta.map(unit).map(UNITS).fillna(1.0).to_numpy()
    e = trees.dbh_in.to_numpy()
    trees["dbh"] = np.where(f > 1, np.rint(e / f), e)
    DIAG["units"] = {k: v for k, v in unit.items() if v != "inch"}
    return trees


# --------------------------------------------------------------------------
# stage 1: which size measure did the selection use, and with what probability
# --------------------------------------------------------------------------
def stage1(size, n):
    """Certainty set, step, cumulated sizes and inclusion probabilities."""
    size = size.sort_index().astype(float)
    pi = pd.Series(0.0, index=size.index)
    rest, m = size.copy(), n
    while m > 0 and len(rest):
        take = rest.index[rest >= rest.sum() / m - 1e-9]
        if len(take) == 0:
            break
        pi[take] = 1.0
        rest, m = rest.drop(take), m - len(take)
    if m > 0:
        pi[rest.index] = m * rest / rest.sum()
    return pi, rest, m


def start_share(size, n, selected):
    """Share of random starts that give exactly the selected neighbourhoods
    and, over the starts, the largest share of them that is reproduced."""
    pi, rest, m = stage1(size, n)
    certain = set(pi.index[pi >= 1])
    if m <= 0:
        return float(certain == selected), len(certain & selected) / len(selected)
    step, hi = rest.sum() / m, rest.cumsum().to_numpy()
    cuts = np.unique(np.r_[0.0, step, np.mod(hi, step)])
    mid, width = (cuts[1:] + cuts[:-1]) / 2, np.diff(cuts) / step
    share = best = 0.0
    for u, w in zip(mid, width):
        if w < 1e-10:
            continue
        i = np.searchsorted(hi, u + step * np.arange(m), side="right")
        got = set(rest.index[np.minimum(i, len(rest) - 1)]) | certain
        best = max(best, len(got & selected) / len(selected))
        if got == selected:
            share += w
    return share, best


def neighbourhoods(frame, samp):
    nt = frame.groupby(["borough", "nta"]).agg(
        M=("block_id", "size"), size05=("trees_2005", "sum")).reset_index()
    nt["T"] = nt.size05 / nt.M
    nt["sampled"] = nt.nta.isin(set(samp.nta))
    score = {"size05": 0.0, "M": 0.0}
    DIAG["stage1"] = {}
    for b, g in nt.groupby("borough"):
        sel = set(g.nta[g.sampled])
        if not sel:
            continue
        for col in score:
            sh, best = start_share(g.set_index("nta")[col], N_SELECT.get(b, len(sel)), sel)
            DIAG["stage1"][b, col] = (round(sh, 4), round(best, 3))
            score[col] += np.log(sh) if sh > 0 else -50.0 - 50.0 * (1 - best)
    used = "M" if score["M"] > score["size05"] else "size05"
    DIAG["size_measure"] = "block faces" if used == "M" else "trees_2005"
    nt["pi"] = 1.0
    for b, g in nt.groupby("borough"):
        n = N_SELECT.get(b, max(1, int(g.sampled.sum())))
        nt.loc[g.index, "pi"] = stage1(g.set_index("nta")[used], n)[0].reindex(g.nta).to_numpy()
    return nt


# --------------------------------------------------------------------------
# block totals
# --------------------------------------------------------------------------
def block_values(trees, samp):
    live = (trees.status == "Alive").to_numpy()
    d = trees.dbh.to_numpy()
    has_d = live & (d >= 1) & (d <= 60)
    must = live & (d >= 18) & (d <= 60)           # every one of these is rated
    other = live & ~must
    rated = live & (trees.condition != "").to_numpy()
    poor = rated & (trees.condition == "Poor").to_numpy()

    # departure 8: interval of the systematic rating sample
    pos = np.flatnonzero(rated[other])
    gaps = np.bincount(np.diff(pos)) if len(pos) > 1 else np.array([0, 1])
    DIAG["rating_interval"] = int(gaps.argmax())
    DIAG["rating_interval_share"] = float(gaps.max() / max(1, gaps.sum()))
    DIAG["must_rate_unrated"] = int((must & ~rated).sum())
    k = other.sum() / max(1, len(pos))
    DIAG["rating_weight"] = float(k)

    # poor: model p(diameter class, borough) + weighted residual of rated trees
    cls = np.digitize(d, [1, 4, 7, 11])
    ro = rated & other
    p0 = poor[ro].mean() if ro.any() else 0.0
    n_c = np.bincount(cls[ro], minlength=5)
    p_c = (np.bincount(cls[ro], poor[ro], minlength=5) + 20 * p0) / (n_c + 20)
    bor = pd.factorize(trees.borough)[0]
    exp_b = np.bincount(bor[ro], p_c[cls[ro]], minlength=bor.max() + 1)
    adj = (np.bincount(bor[ro], poor[ro], minlength=bor.max() + 1) + 10) / (exp_b + 10)
    p = p_c[cls] * adj[bor]
    y_poor = np.where(other, p + k * ro * (poor - p), 0.0) + (must & poor)
    miss = must & ~rated                           # should not happen
    if miss.any():
        y_poor[miss] = poor[must & rated].mean() if (must & rated).any() else p0

    v = pd.DataFrame({
        "block_id": trees.block_id, "n": 1.0, "live": live, "dead": ~live,
        "nd": has_d, "sd": np.where(has_d, d, 0.0),
        "large": live & (d >= 24) & (d <= 60), "poor": y_poor,
        "plane": live & (trees.species == "Platanus x acerifolia"),
        "oak": live & trees.species.str.startswith("Quercus").to_numpy(),
    })
    v = v.astype({c: float for c in v.columns if c != "block_id"})
    v = v.groupby("block_id").sum()
    return samp[samp.disposition == "completed"].merge(
        v, left_on="block_id", right_index=True, how="left").fillna(
            {c: 0.0 for c in v.columns})


# --------------------------------------------------------------------------
# block faces without an inventory: lost session or passed over
# --------------------------------------------------------------------------
def missing_runs(trees, samp):
    """Runs of not-completed blocks between consecutive sessions with the
    number of running numbers that are missing there (None after the last)."""
    run = (trees.tree_id.astype("int64") % 10000).groupby(trees.block_id).agg(["min", "max"])
    lo, hi = run["min"].to_dict(), run["max"].to_dict()
    runs = []
    for nta, g in samp.sort_values("block_id").groupby("nta"):
        last, pend = 0, []
        for b, t, disp in zip(g.block_id, g.trees_2005, g.disposition):
            if disp == "completed":
                if b in lo:
                    if pend:
                        runs.append((nta, pend, max(0, lo[b] - last - 1)))
                    last, pend = hi[b], []
            else:
                pend.append((b, t))
        if pend:
            runs.append((nta, pend, None))
    return runs


def explain_missing(trees, samp, comp):
    """For each not-completed block: P(session lost) and the distribution of
    the number of records g the lost session had opened."""
    runs = missing_runs(trees, samp)
    sure_pass = [(nta, t) for nta, pend, G in runs if G == 0 for _, t in pend]
    n_ass = samp.groupby("nta").size()
    n_pass = pd.Series([x[0] for x in sure_pass], dtype=object).value_counts()
    q_nta = (n_pass.reindex(n_ass.index).fillna(0) / n_ass)
    # relative chance of being passed over by trees_2005, affected offices only
    edges = [1, 3, 6, 10, 15, 25]
    aff = samp[samp.nta.isin(n_pass.index)]
    if len(aff):
        obs = np.bincount(np.digitize([x[1] for x in sure_pass], edges), minlength=7)
        tot = np.bincount(np.digitize(aff.trees_2005, edges), minlength=7)
        rel = (obs + 0.5 * obs.sum() / tot.sum()) / (tot + 0.5) / (obs.sum() / tot.sum())
    else:
        rel = np.ones(7)

    # P(N >= g | t) from completed blocks, by class of trees_2005
    tc = np.digitize(comp.trees_2005, edges)
    nmax = 400
    surv, lossable = [], []
    n_c = np.minimum(comp.n.to_numpy().astype(int), nmax - 1)
    for c in range(7):
        h = np.bincount(n_c[tc == c], minlength=nmax) + 0.5 * np.bincount(n_c, minlength=nmax) / len(n_c)
        surv.append(np.cumsum(h[::-1])[::-1] / h.sum())
        lossable.append((h * np.arange(nmax)).sum() / h.sum())

    rows = []
    n_rec = trees.groupby("nta").size()
    gap_total = {}
    for nta, pend, G in runs:
        gap_total.setdefault(nta, [0, 0])
        gap_total[nta][0] += min(G or 0, 1) * len(pend)
        gap_total[nta][1] += G or 0
    for nta, pend, G in runs:
        lost0, extra = gap_total[nta]
        haz = (lost0 + 0.02) / (n_rec.get(nta, 0) + extra + 1.0)
        c = [int(np.digitize(t, edges)) for _, t in pend]
        q = [min(0.98, max(1e-4, q_nta[nta] * rel[x])) for x in c]
        L = [(1 - qq) * haz for qq in q]        # per opened record, times P(N>=g)
        if G is None:
            for (b, t), x, qq in zip(pend, c, q):
                pl = (1 - qq) * min(0.95, haz * lossable[x])
                rows.append((b, nta, t, pl / max(pl + qq, 1e-12), {0: 1.0}))
            continue
        if G == 0:
            rows += [(b, nta, t, 0.0, {0: 1.0}) for b, t in pend]
            continue
        # forward-backward over the split of the gap between the blocks
        m = len(pend)
        dens = []
        for x, l, qq in zip(c, L, q):
            a = np.zeros(G + 1)
            a[0] = qq
            g = np.arange(1, G + 1)
            a[1:] = l * surv[x][np.minimum(g, nmax - 1)] + 1e-12
            dens.append(a)
        fwd = [np.r_[1.0, np.zeros(G)]]
        for a in dens:
            fwd.append(np.convolve(fwd[-1], a)[:G + 1])
        bwd = [np.r_[1.0, np.zeros(G)]]
        for a in dens[::-1]:
            bwd.append(np.convolve(bwd[-1], a)[:G + 1])
        bwd = bwd[::-1]
        for i, (b, t) in enumerate(pend):
            rest = np.convolve(fwd[i], bwd[i + 1])[:G + 1]
            post = dens[i] * rest[::-1]
            post = post / post.sum()
            pl = 1 - post[0]
            keep = {int(g): post[g] / max(pl, 1e-12) for g in range(1, G + 1)
                    if post[g] > 1e-4}
            rows.append((b, nta, t, pl, keep or {1: 1.0}))
    miss = pd.DataFrame(rows, columns=["block_id", "nta", "trees_2005", "p_lost", "g"])

    # chance per record that the handheld freezes, by neighbourhood, shrunk
    lost = miss.groupby("nta").p_lost.sum().reindex(n_ass.index).fillna(0.0)
    opened = (n_rec.reindex(n_ass.index).fillna(0.0)
              + pd.Series({a: x[1] for a, x in gap_total.items()}, dtype=float)
              .reindex(n_ass.index).fillna(0.0))
    pbar = lost.sum() / max(1.0, opened.sum())
    haz = pd.Series(0.0, index=n_ass.index)
    if pbar > 0:
        r = lost / opened.clip(lower=1)
        chi = (opened * (r - pbar) ** 2).sum() - (len(r) - 1) * pbar * (1 - pbar)
        tau2 = max(1e-9, chi / (opened.sum() - (opened ** 2).sum() / opened.sum()))
        a = pbar * (1 - pbar) / tau2
        haz = (lost + a * pbar) / (opened + a)
    DIAG["not_completed"] = len(miss)
    DIAG["lost_sessions"] = float(miss.p_lost.sum())
    DIAG["passed_over"] = float((1 - miss.p_lost).sum()) if len(miss) else 0.0
    DIAG["offices_with_passed_over"] = int(len(n_pass))
    DIAG["freeze_chance_per_record"] = float(pbar)
    return miss, haz


def impute_lost(miss, comp, haz, borough_of, cols):
    """Mean of completed 'donor' blocks that are like the lost one: similar
    trees_2005, at least as many records as the lost session had opened,
    mostly from the same neighbourhood, reweighted for their own chance of
    having been lost."""
    lost = miss[miss.p_lost > 1e-6].reset_index(drop=True)
    if not len(lost):
        return lost.assign(borough="", **{c: 0.0 for c in cols}), np.zeros((0, len(comp)))
    n = comp.n.to_numpy()
    surv = np.exp(n * np.log1p(-np.minimum(comp.nta.map(haz).to_numpy(), 0.5)))
    root = np.sqrt(comp.trees_2005.to_numpy())
    nta, bor = comp.nta.to_numpy(), comp.borough.to_numpy()
    Y = comp[cols].to_numpy()
    omega = np.zeros((len(lost), len(comp)))    # share of each donor
    lost["borough"] = lost.nta.map(borough_of)
    base = {}
    for b in lost.borough.unique():
        base[b] = np.where(bor == b, 1.0, 0.02)
    for i, (t, a, b, gs) in enumerate(zip(lost.trees_2005, lost.nta, lost.borough, lost.g)):
        w = np.where(nta == a, 1.0, OTHER_NTA_DONOR * base[b]) / surv
        w = w * np.exp(-0.5 * ((root - np.sqrt(t)) / DONOR_BANDWIDTH) ** 2) + w * 1e-5
        acc = 0.0
        for g, pg in gs.items():
            ww = w * (1 - surv) if g == 0 else w * (n >= g)
            if ww.sum() <= 0:
                ww = w * (n >= min(g, n.max()))
            acc = acc + pg * ww / ww.sum()
        omega[i] = acc / acc.sum()
    return pd.concat([lost, pd.DataFrame(omega @ Y, columns=cols)], axis=1), omega


# --------------------------------------------------------------------------
# estimation
# --------------------------------------------------------------------------
BOROUGHS = sorted(N_SELECT)
# prior standard deviations of the coefficients in units of the residual
# standard deviation of y: slope up to 30 trees, bends at 4 and 12, slope
# above 30, step at 0, and one deviation of the slope per borough
PRIOR_SD = np.array([0.5, 0.04, 0.04, 0.02, 0.3] + [0.06] * len(BOROUGHS))
NB = len(PRIOR_SD)


def basis(t, borough):
    t, borough = np.asarray(t, float), np.asarray(borough, dtype=object)
    c = np.minimum(t, 30)
    return np.c_[c, np.maximum(c - 4, 0), np.maximum(c - 12, 0),
                 np.maximum(t - 30, 0), t == 0,
                 np.c_[[c * (borough == b) for b in BOROUGHS]].T].astype(float)


class Estimator:
    def __init__(self, frame, nt, comp, lost, haz, omega):
        self.nt = nt = nt.reset_index(drop=True)
        code = {a: i for i, a in enumerate(nt.nta)}
        self.K = len(nt)
        self.ci = comp.nta.map(code).to_numpy()
        self.li = lost.nta.map(code).to_numpy(dtype=int) if len(lost) else np.zeros(0, int)
        self.comp, self.lost = comp, lost
        self.cw = np.exp(-comp.n.to_numpy() * np.log1p(-np.minimum(comp.nta.map(haz).to_numpy(), 0.5)))
        self.lw = lost.p_lost.to_numpy(dtype=float) if len(lost) else np.zeros(0)
        self.Bc, self.Bl = basis(comp.trees_2005, comp.borough), basis(lost.trees_2005, lost.borough) if len(lost) else np.zeros((0, NB))
        fi = frame.nta.map(code).to_numpy()
        Bf = basis(frame.trees_2005, frame.borough)
        self.M = nt.M.to_numpy(float)
        self.Bpop = np.c_[[np.bincount(fi, Bf[:, j], self.K) for j in range(Bf.shape[1])]].T / self.M[:, None]
        # within-neighbourhood centred basis for the pooled fit
        W = np.bincount(self.ci, self.cw, self.K)
        mean = np.c_[[np.bincount(self.ci, self.cw * self.Bc[:, j], self.K) for j in range(NB)]].T / np.maximum(W, 1e-12)[:, None]
        self.X = self.Bc - mean[self.ci]
        XtW = (self.X * self.cw[:, None]).T
        self.P = np.linalg.inv(XtW @ self.X + np.diag(PRIOR_SD ** -2.0)) @ XtW
        self.b_live = self.P @ comp["live"].to_numpy()
        self.Bbar = None
        self.n_c = np.bincount(self.ci, minlength=self.K).astype(float)
        self.s = nt.sampled.to_numpy() & (self.n_c >= 2)
        self.W = W
        self.between = {}
        # donor shares by neighbourhood of the lost block, donors in use only
        self.rows = []
        for k in np.unique(self.li):
            j = np.flatnonzero(self.li == k)
            use = np.flatnonzero(omega[j].sum(0) > 1e-7)
            self.rows.append((k, j, use, omega[np.ix_(j, use)] * self.lw[j, None]
                              / np.maximum(1 - omega[np.ix_(j, use)], 0.2)))

    def level2(self, yc, yl, key=None):
        """Mean of y per block face for each sampled neighbourhood + variance."""
        K, ci, li = self.K, self.ci, self.li
        b = self.P @ yc
        m_c, m_l, m_pop = self.Bc @ b, self.Bl @ b, self.Bpop @ b
        rc, rl = yc - m_c, yl - m_l
        # random slopes run along one common score of trees_2005
        z_pop = self.Bpop @ self.b_live
        zc, zl = self.Bc @ self.b_live - z_pop[ci], self.Bl @ self.b_live - z_pop[li]
        i = np.r_[ci, li]
        w = np.r_[np.ones(len(ci)), self.lw]
        r, z = np.r_[rc, rl], np.r_[zc, zl]
        n = np.maximum(np.bincount(i, w, K), 1e-9)
        rb, zb = np.bincount(i, w * r, K) / n, np.bincount(i, w * z, K) / n
        Szz = np.bincount(i, w * (z - zb[i]) ** 2, K)
        Szr = np.bincount(i, w * (z - zb[i]) * (r - rb[i]), K)
        # residual variance, from completed blocks with loss weights
        cw, W = self.cw, np.maximum(self.W, 1e-9)
        cm = np.bincount(ci, cw * rc, K) / W
        nc = self.n_c
        v = np.bincount(ci, cw * (rc - cm[ci]) ** 2, K) / W * nc / np.maximum(nc - 1, 1)
        s = self.s
        vb = np.zeros(K)
        for bo in self.nt.borough.unique():
            q = (self.nt.borough == bo).to_numpy()
            if (q & s).any():
                vb[q] = np.average(v[q & s], weights=nc[q & s])
        v = (np.maximum(nc - 1, 0) * v + 10 * vb) / (np.maximum(nc - 1, 0) + 10)
        # neighbourhood-specific slope on the fitted 2005 curve, shrunk
        # around a value that may rise with the neighbourhood's own level
        ok = s & (Szz > 1e-9)
        prior, tau2 = np.zeros(K), 0.0
        if ok.sum() > 5:
            wt = Szz[ok] / np.maximum(v[ok], 1e-12)
            raw = Szr[ok] / Szz[ok]
            lev = (m_pop + rb - self.level_on_slope * raw.mean() * zb)[ok]
            lev = lev - np.average(lev, weights=wt)
            sll = max((wt * lev ** 2).sum(), 1e-12)
            kappa = (wt * lev * raw).sum() / sll
            err = wt * lev * (raw - kappa * lev)
            t2 = kappa ** 2 / max((err ** 2).sum() / sll ** 2, 1e-300)
            kappa *= max(0.0, 1 - 4 / max(t2, 1e-9))    # only if clearly there
            prior[ok] = kappa * lev
            tau2 = (wt * ((raw - prior[ok]) ** 2 - v[ok] / Szz[ok])).sum() / wt.sum()
            tau2 = max(tau2, 0.0)
        with np.errstate(divide="ignore", invalid="ignore"):
            den = Szz + (v / tau2 if tau2 > 0 else np.inf)
        den = np.where(den > 0, den, np.inf)
        slope = prior + (Szr - prior * Szz) / den
        a = rb - slope * zb
        # variance of the mean residual: a completed block contributes through
        # its own residual and through every lost block it stands in for
        own = rc - rb[ci]
        ss = np.bincount(ci, own ** 2, K) + np.bincount(li, (self.lw * (rl - rb[li])) ** 2, K)
        for k, jj, use, om in self.rows:
            don = om.T @ np.ones(len(jj)) * yc[use] - om.T @ yl[jj]
            mine = np.where(ci[use] == k, own[use], 0.0)
            ss[k] += ((mine + don) ** 2 - mine ** 2).sum()
        ve = ss / np.maximum(n - 1, 1)               # variance per assigned block
        ve = ve * (1 + LOSS_INFLATION * (1 - np.minimum(nc / n, 1)))
        for bo in self.nt.borough.unique():
            q = (self.nt.borough == bo).to_numpy()
            if (q & s).any():
                vb[q] = np.average(ve[q & s], weights=n[q & s])
                self.between["within", key, bo] = vb[q][0]
                plan = PRIOR.get(("within", key, bo))
                if plan is not None and vb[q][0] > 0:      # equal weight
                    adj = 0.5 + 0.5 * plan / vb[q][0]
                    ve[q] *= adj
                    vb[q] *= adj
        ve = (np.maximum(n - 1, 0) * ve + 10 * vb) / (np.maximum(n - 1, 0) + 10)
        va = ve / n + zb ** 2 * v / den
        # covariance of the pooled coefficients, clustered by neighbourhood
        if self.Bbar is None:
            BB = np.r_[self.Bc, self.Bl]
            self.Bbar = np.c_[[np.bincount(i, w * BB[:, j], K) for j in range(NB)]].T / n[:, None]
        e = rc - cm[ci]
        inf = np.c_[[np.bincount(ci, self.P[j] * e, K) for j in range(NB)]]
        self.Vb = inf @ inf.T * K / max(1, K - 5)
        return m_pop, a, va, n

    level_on_slope = 1.0
    omega0 = 0.4

    def totals(self, yc, yl, key=None):
        """Estimated total, variance and degrees of freedom by borough."""
        nt, M = self.nt, self.M
        m_pop, a, va, n = self.level2(yc, yl, key)
        T, pi = nt["T"].to_numpy(), nt.pi.to_numpy()
        out = {}
        bor = nt.borough.to_numpy()
        blocks = []
        for b in pd.unique(bor):
            q = bor == b
            blocks.append((b, np.flatnonzero(q & self.s), np.flatnonzero(q & ~self.s)))
        # pooled between-neighbourhood slope on mean trees_2005
        weight = lambda S: M[S] * (np.maximum(1 / np.maximum(pi[S], 1e-6) - 1, 0) + self.omega0)
        stat = []
        for b, S, U in blocks:
            if len(S) < 4:
                continue
            om = weight(S)
            x = T[S] - np.average(T[S], weights=om)
            y = a[S] - np.average(a[S], weights=om)
            Sxx = (om * x * x).sum()
            be = (om * x * y).sum() / Sxx
            s2 = (om * (y - be * x) ** 2).sum() / om.sum() * len(S) / (len(S) - 2)
            stat.append((b, be, s2 * (om ** 2 * x * x).sum() / Sxx ** 2))
        if stat:
            be = np.array([x[1] for x in stat]); vb = np.array([max(x[2], 1e-12) for x in stat])
            mu = np.average(be, weights=1 / vb)
            Q = ((be - mu) ** 2 / vb).sum()
            t2 = max(0.0, (Q - (len(be) - 1)) / ((1 / vb).sum() - (1 / vb ** 2).sum() / (1 / vb).sum())) if len(be) > 1 else 0.0
            for _ in range(5):
                mu = np.average(be, weights=1 / (vb + t2))
        shr = {x[0]: ((t2 / (t2 + max(x[2], 1e-12))), mu) for x in stat} if stat else {}
        for b, S, U in blocks:
            if len(S) == 0:                      # nothing completed in the borough
                S_all = np.flatnonzero(self.s)
                mean_a, var_a = a[S_all].mean(), a[S_all].var(ddof=1)
                est = (M[U] * (m_pop[U] + mean_a)).sum()
                out[b] = (est, 0.0, M[U].sum() ** 2 * var_a, 3.0, np.zeros(NB))
                continue
            om = weight(S)
            om = om / om.sum()
            h, mu_b = shr.get(b, (0.0, 0.0))
            xm = om @ T[S]
            x = T[S] - xm
            Sxx = max((om * x * x).sum(), 1e-12)
            slope = h * (om * x * a[S]).sum() / Sxx + (1 - h) * mu_b
            alpha = om @ a[S]
            MU = M[U].sum()
            xU = (M[U] * (T[U] - xm)).sum()
            est = (M[S] * (m_pop[S] + a[S])).sum() + (M[U] * m_pop[U]).sum() + MU * alpha + xU * slope
            c = MU * om + xU * h * om * x / Sxx
            res = a[S] - alpha - slope * x
            df = max(1.0, 1 / (om ** 2).sum() - 1 - h)
            tot2 = (om * res ** 2).sum() / max(1e-9, 1 - (om ** 2).sum() * (1 + h))
            s2u = max(tot2 - (om * va[S]).sum(), 0.05 * tot2)
            self.between[key, b] = s2u
            if (key, b) in PRIOR:                # two estimates, equal weight
                s2u, df = 0.5 * (s2u + PRIOR[key, b]), 2 * df
            fpc = np.clip(1 - n[S] / M[S], 0, 1)
            V = ((c ** 2 + 2 * c * M[S] * fpc + M[S] ** 2 * fpc) * va[S]).sum()
            Vb = s2u * ((c ** 2).sum() + (M[U] ** 2).sum())
            G = (M[S] @ (self.Bpop[S] - self.Bbar[S]) + M[U] @ self.Bpop[U]
                 - c @ self.Bbar[S])
            out[b] = (est, V, Vb, df, G)
        return out

    def total(self, name=None, ratio=None, boroughs=None):
        c, l = self.comp, self.lost
        if ratio is None:
            yc, yl = c[name].to_numpy(), l[name].to_numpy(dtype=float)
        else:
            y, x, R = ratio
            yc = c[y].to_numpy() - R * c[x].to_numpy()
            yl = (l[y].to_numpy(dtype=float) - R * l[x].to_numpy(dtype=float))
        t = self.totals(yc, yl, name if ratio is None else ratio[0] + '/' + ratio[1])
        t = {b: v for b, v in t.items() if boroughs is None or b in boroughs}
        est = sum(v[0] for v in t.values())
        Vw = sum(v[1] for v in t.values())
        Vb = sum(v[2] for v in t.values())
        G = sum(v[4] for v in t.values())
        Vp = float(G @ self.Vb @ G)
        V = Vw + Vb + Vp
        d = sum((v[2]) ** 2 / v[3] for v in t.values()) + (Vw + Vp) ** 2 / 150.0
        return est, V, (V * V / d if d > 0 else 200.0)


def run(path):
    DIAG.clear()
    frame, samp, trees = read_season(path)
    trees = convert_diameters(drop_double_uploads(trees, samp))
    nt = neighbourhoods(frame, samp)
    comp = block_values(trees, samp)
    miss, haz = explain_missing(trees, samp, comp)
    cols = ["live", "dead", "nd", "sd", "large", "poor", "plane", "oak"]
    lost, omega = impute_lost(miss, comp, haz, dict(zip(nt.nta, nt.borough)), cols)
    E = Estimator(frame, nt, comp, lost, haz, omega)
    res = {}

    def put(name, est, V, df, scale=1.0, hi=np.inf):
        half = SE_FACTOR[name] * stats.t.ppf(0.975, max(df, 2.0)) * np.sqrt(max(V, 0.0))
        est = min(max(est, 0.0), hi / scale)
        res[name] = tuple(scale * x for x in (est, max(est - half, 0.0), min(est + half, hi / scale)))

    put("live_trees", *E.total("live"))
    put("dead_and_stumps", *E.total("dead"))
    put("large_trees", *E.total("large"))
    put("planetree_live", *E.total("plane"))
    put("manhattan_live", *E.total("live", boroughs={"Manhattan"}))
    x_total = {x: E.total(x)[0] for x in ('nd', 'live')}
    for name, y, x, scale, hi in (("mean_dbh_in", "sd", "nd", 1.0, 60.0),
                                  ("poor_condition_pct", "poor", "live", 100.0, 100.0),
                                  ("oak_pct", "oak", "live", 100.0, 100.0)):
        X = x_total[x]
        R = comp[y].sum() / max(comp[x].sum(), 1e-9)
        for _ in range(2):
            d, V, df = E.total(ratio=(y, x, R))
            R += d / X
        put(name, R, V / X ** 2, df, scale, hi)
    DIAG["variance_components"] = E.between
    return res


def write(res, path):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("quantity,estimate,ci_low,ci_high\n")
        for q in QUANTITIES:
            e, lo, hi = (float(f"{x:.6f}") for x in res[q])
            lo, hi = min(lo, e), max(hi, e)
            fh.write(f"{q},{e:.6f},{lo:.6f},{hi:.6f}\n")


def fallback(path):
    """Plain expansion estimates, only for files the main route cannot read."""
    frame, samp, trees = read_season(path)
    trees = convert_diameters(drop_double_uploads(trees, samp))
    comp = block_values(trees, samp)
    size = frame.groupby("nta").size()
    w = comp.nta.map(size) / comp.groupby("nta").block_id.transform("size")
    share = frame.groupby("borough").size() / w.groupby(comp.borough).sum()
    w = (w * comp.borough.map(share)).to_numpy()
    tot = {c: float((w * comp[c]).sum()) for c in
           ("live", "dead", "nd", "sd", "large", "poor", "plane", "oak")}
    man = float((w * comp.live)[comp.borough == "Manhattan"].sum())
    val = {"live_trees": (tot["live"], .04), "dead_and_stumps": (tot["dead"], .1),
           "mean_dbh_in": (tot["sd"] / tot["nd"], .03), "large_trees": (tot["large"], .12),
           "poor_condition_pct": (100 * tot["poor"] / tot["live"], .15),
           "planetree_live": (tot["plane"], .17), "manhattan_live": (man, .07),
           "oak_pct": (100 * tot["oak"] / tot["live"], .1)}
    return {k: (v, v * (1 - h), v * (1 + h)) for k, (v, h) in val.items()}


def main():
    try:
        res = run(sys.argv[1])
        if not all(np.isfinite(res[q]).all() for q in QUANTITIES):
            raise ValueError("non-finite result")
    except Exception as exc:
        print("main route failed:", repr(exc))
        res = fallback(sys.argv[1])
    write(res, sys.argv[2])
    for k, v in DIAG.items():
        print(k, v)
    return 0


if __name__ == "__main__":
    sys.exit(main())
