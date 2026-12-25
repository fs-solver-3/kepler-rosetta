#!/usr/bin/env python3
"""Population estimates from one season of the street-tree sample inventory.

Usage: python3 estimate.py SEASON_DIR OUT_CSV        (see METHODS.md)

Set the environment variable SEASON_REPORT=1 to print the diagnostics of the
season's files to stderr.
"""
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

QUANTITIES = ["live_trees", "dead_and_stumps", "mean_dbh_in", "large_trees",
              "poor_condition_pct", "planetree_live", "manhattan_live", "oak_pct"]
VARS = ["n", "live", "dead", "diam", "measured", "large", "poor", "plane", "oak"]
UNIT = {"inch": 1.0, "circumference": np.pi, "cm": 2.54}
X_KNOTS = [5.0, 15.0, 30.0, 60.0]


# --------------------------------------------------------------------------
# reading and cleaning
# --------------------------------------------------------------------------
def load(season_dir):
    def rd(name):
        d = pd.read_csv(os.path.join(season_dir, name), dtype=str,
                        keep_default_na=False, encoding="utf-8-sig")
        d.columns = [c.strip() for c in d.columns]
        for c in d.columns:
            d[c] = d[c].str.strip()
        return d
    frame, sample, trees = (rd("frame_blocks.csv"), rd("sample_blocks.csv"),
                            rd("trees.csv"))
    for d in (frame, sample, trees):
        d["block_id"] = pd.to_numeric(d["block_id"]).astype(np.int64)
    frame["x"] = pd.to_numeric(frame["trees_2005"], errors="coerce").fillna(0.0)
    trees["tree_id"] = pd.to_numeric(trees["tree_id"]).astype(np.int64)
    trees["entry"] = pd.to_numeric(trees["dbh_in"], errors="coerce").fillna(0.0)
    frame = (frame.drop_duplicates("block_id").sort_values("block_id")
             .reset_index(drop=True))
    sample = sample.drop_duplicates("block_id")[["block_id", "disposition"]]
    sample = (sample.merge(frame[["block_id", "borough", "nta", "x"]], on="block_id")
              .sort_values(["nta", "block_id"]).reset_index(drop=True))
    return frame, sample, trees


def drop_second_uploads(trees, info):
    """Departure 5: a record identifier can occur once only."""
    again = trees.duplicated(["block_id", "tree_id"])
    info["duplicate_records"] = int(again.sum())
    info["duplicate_sessions"] = int(trees.loc[again, "block_id"].nunique())
    return trees[~again].sort_values(["block_id", "tree_id"]).reset_index(drop=True)


# --------------------------------------------------------------------------
# departures 6 and 7: unit of the diameter entry, by neighbourhood
# --------------------------------------------------------------------------
def detect_units(trees, info):
    """Score inch / circumference / centimetre for every neighbourhood.

    Two sources of evidence: every live tree of 18-60 in is rated whereas the
    others are rated at a rate of about 1 in 5 to 8 (the raters use their own
    diameter tapes), and the entries, once converted, must look like the
    diameters of the other neighbourhoods.
    """
    live = (trees.status == "Alive").to_numpy()
    entry = trees.entry.to_numpy()
    rated = (trees.condition != "").to_numpy()
    nta = trees.nta.to_numpy()
    codes, inv = np.unique(nta, return_inverse=True)
    names = list(UNIT)
    use = live & (entry > 0)
    conv = {u: np.round(entry / UNIT[u]) for u in names}

    rate = 1 / 6.0
    pattern = np.zeros((len(codes), 3))
    for k, u in enumerate(names):
        big = (conv[u] >= 18) & (conv[u] <= 60)
        ll = np.where(big, np.where(rated, -0.01, -4.6),
                      np.where(rated, np.log(rate), np.log(1 - rate)))
        pattern[:, k] = np.bincount(inv[use], ll[use], minlength=len(codes))

    unit = pattern.argmax(1)
    score = pattern
    for _ in range(4):
        d = np.choose(unit[inv], [conv[u] for u in names])
        ok = use & (d <= 60)
        pmf = np.bincount(d[ok].astype(int), minlength=61)[:61] + 0.5
        pmf = pmf / pmf.sum()
        score = pattern.copy()
        for k, u in enumerate(names):
            # density per whole unit of the entry; values above 60 in are rare
            dd = conv[u]
            inside = dd <= 60
            back = np.round(dd * UNIT[u]) == entry
            lp = np.full(len(dd), np.log(1e-5))
            p = pmf[np.where(inside, dd, 0).astype(int)] / UNIT[u]
            # an entry may be the rounded multiple of a whole-inch diameter
            exact = np.log(np.where(back, p * UNIT[u], 1e-5))
            lp = np.where(inside, np.log(p), lp)
            exact = np.where(inside, exact, np.log(1e-5))
            a = np.bincount(inv[use], lp[use], minlength=len(codes))
            b = np.bincount(inv[use], exact[use], minlength=len(codes))
            score[:, k] += np.maximum(a, b)
        new = score.argmax(1)
        if (new == unit).all():
            break
        unit = new
    info["units"] = {c: names[u] for c, u in zip(codes, unit) if u != 0}
    top = np.sort(score, axis=1)
    info["unit_min_margin"] = float((top[:, -1] - top[:, -2]).min())
    return np.choose(unit[inv], [conv[u] for u in names])


def rating_weights(trees, info):
    """Departure 8: weight of a rated tree outside the 18-60 in class."""
    live = (trees.status == "Alive").to_numpy()
    d = trees.d.to_numpy()
    rated = (trees.condition != "").to_numpy()
    big = live & (d >= 18) & (d <= 60)
    small = live & ~big
    pos = np.flatnonzero(rated[small])
    step, share = 5, 0.0
    if len(pos) > 1:
        gaps = np.diff(pos)
        val, cnt = np.unique(gaps, return_counts=True)
        step, share = int(val[cnt.argmax()]), float(cnt.max() / cnt.sum())
    info["rating_step"], info["rating_step_share"] = step, share
    info["big_unrated"] = int((big & ~rated).sum())
    w = np.zeros(len(trees))
    for cls in (big, small):
        r = cls & rated
        if r.any():
            w[r] = cls.sum() / r.sum()
    return w


# --------------------------------------------------------------------------
# departure 1: stage 1 inclusion probabilities
# --------------------------------------------------------------------------
def stage1_design(size, n):
    """Take-all neighbourhoods and the systematic remainder (sorted by nta)."""
    rest = size.sort_index().astype(float)
    sure = []
    while len(sure) < n and len(rest):
        q = rest.index[rest.to_numpy() >= rest.sum() / (n - len(sure))]
        if len(q) == 0:
            break
        sure += list(q)
        rest = rest.drop(q)
    return sure, rest, n - len(sure)


def start_share(size, chosen):
    """Share of the random starts that give exactly the neighbourhoods chosen."""
    sure, rest, k = stage1_design(size, len(chosen))
    if not set(sure) <= chosen:
        return 0.0
    want = chosen - set(sure)
    if k <= 0:
        return 1.0 if not want else 0.0
    cum = np.cumsum(rest.to_numpy())
    step = cum[-1] / k
    cuts = np.unique(np.r_[0.0, cum % step, step])
    mids, width = (cuts[1:] + cuts[:-1]) / 2, np.diff(cuts)
    names = rest.index.to_numpy()
    good = 0.0
    for m, w in zip(mids, width):
        if w <= 1e-9 * step:
            continue
        i = np.searchsorted(cum, m + step * np.arange(k), side="right")
        if set(names[np.minimum(i, len(names) - 1)]) == want:
            good += w
    return good / step


def detect_stage1(frame, sample, info):
    chosen = sample.groupby("borough").nta.agg(set)
    by = frame.groupby(["borough", "nta"]).x
    sizes = {"trees_2005": by.sum(), "block_count": by.size().astype(float)}
    score, shares = {}, {}
    for name, s in sizes.items():
        shares[name] = {b: start_share(s[b], c) for b, c in chosen.items()}
        score[name] = sum(np.log(max(v, 1e-6)) for v in shares[name].values())
    pick = ("block_count" if score["block_count"] > score["trees_2005"]
            else "trees_2005")
    info["stage1_size"], info["stage1_shares"] = pick, shares
    pi = {}
    for b, c in chosen.items():
        sure, rest, k = stage1_design(sizes[pick][b], len(c))
        p = {a: 1.0 for a in sure}
        if k > 0:
            p.update((rest * k / rest.sum()).clip(1e-4, 1.0).to_dict())
        pi.update({a: p.get(a, 1.0) for a in c})
    return pi


# --------------------------------------------------------------------------
# departures 3 and 4: what happened to the block faces without an inventory
# --------------------------------------------------------------------------
def build_slots(sample, trees):
    """Runs of not-completed block faces between two completed ones, with the
    count of running numbers that are missing there (None at the end)."""
    run = trees.tree_id % 10000
    g = run.groupby(trees.block_id)
    lo, hi = g.min(), g.max()
    first = sample.block_id.map(lo).to_numpy()
    last = sample.block_id.map(hi).to_numpy()
    done = sample.done.to_numpy()
    slots, stray = [], 0
    for _, idx in sample.groupby("nta", sort=False).indices.items():
        prev, pend = 0, []
        for i in idx:
            if not done[i]:
                pend.append(i)
            elif first[i] == first[i]:
                gap = int(max(first[i] - prev - 1, 0))
                if pend:
                    slots.append((pend, gap))
                elif gap:
                    stray += 1
                pend, prev = [], last[i]
        if pend:
            slots.append((pend, None))
    return slots, stray


def fit_hazard(events, exposure):
    """Risk that a record freezes the handheld, by neighbourhood: gamma-Poisson
    with a point mass at zero, fitted by maximum likelihood on a grid."""
    if events.sum() == 0:
        return np.zeros(len(events))
    from scipy.special import gammaln
    pos = events > 0
    base = events[pos].sum() / exposure[pos].sum()
    best = None
    for shape in (1, 2, 4, 8, 16, 32, 64, 200):
        for mean in base * np.linspace(0.6, 1.2, 13):
            r = shape / mean
            ll = (gammaln(events + shape) - gammaln(shape) - gammaln(events + 1)
                  + shape * np.log(r / (r + exposure))
                  + events * np.log(exposure / (r + exposure) + 1e-300))
            for p0 in np.linspace(0, 0.95, 20):
                l = np.where(pos, np.log(1 - p0) + ll,
                             np.log(p0 + (1 - p0) * np.exp(ll)))
                if best is None or l.sum() > best[0]:
                    zero = p0 / (p0 + (1 - p0) * np.exp(ll))
                    best = (l.sum(), np.where(pos, 1.0, 1 - zero)
                            * (events + shape) / (exposure + r))
    return best[1]


def basis(x):
    return np.column_stack([np.ones(len(x)), x == 0]
                           + [np.minimum(x, k) for k in X_KNOTS]).astype(float)


def x_group(x):
    return np.digitize(x, [1, 5, 13])


class Tail:
    """Distribution of (records on the face) / (expected records)."""

    def __init__(self, eps, w):
        o = np.argsort(eps)
        self.e = eps[o]
        self.W = np.r_[np.cumsum(w[o][::-1])[::-1], 0.0]
        self.M = np.r_[np.cumsum((w * eps)[o][::-1])[::-1], 0.0]

    def __call__(self, t):
        """P(eps >= t) and E(eps | eps >= t)."""
        i = np.searchsorted(self.e, np.asarray(t, float) - 1e-9)
        s = self.W[i] / self.W[0]
        m = np.where(self.W[i] > 0, self.M[i] / np.maximum(self.W[i], 1e-300), t)
        return s, np.maximum(m, t)


def solve_slot(mu, tails, gap, h, rho):
    """Expected records and probability of having been passed over, for the
    not-completed faces of one run whose sessions used `gap` numbers."""
    k = len(mu)
    if gap is None:
        size = np.arange(1, 121)
    elif gap == 0:
        return mu * np.array([t(0.0)[1] for t in tails]), np.ones(k)
    elif k == 1:
        return np.array([mu[0] * tails[0](gap / mu[0])[1]]), np.zeros(1)
    else:
        size = np.arange(1, gap + 1)
    A, B, P = [], [], []
    for j in range(k):
        s, m = tails[j](size / mu[j])
        a = (1 - rho[j]) * s * h * (1 - h) ** (size - 1)
        mean0 = mu[j] * float(tails[j](0.0)[1])
        if gap is None:
            lost = a.sum()
            q = rho[j] / max(rho[j] + lost, 1e-300)
            e = (a * m).sum() * mu[j] / lost if lost > 0 else mean0
            A.append(q * mean0 + (1 - q) * e)
            P.append(q)
        else:
            A.append(np.r_[rho[j], a])
            B.append(np.r_[rho[j] * mean0, a * m * mu[j]])
    if gap is None:
        return np.array(A), np.array(P)
    out, ps = np.zeros(k), np.zeros(k)
    for j in range(k):
        other = np.array([1.0])
        for i in range(k):
            if i != j:
                other = np.convolve(other, A[i])[:gap + 1]
        other = np.r_[other, np.zeros(gap + 1 - len(other))][::-1]
        tot = float((other * A[j]).sum())
        if tot <= 0:
            out[j], ps[j] = max(mu[j], gap / k), 0.0
        else:
            out[j] = float((other * B[j]).sum()) / tot
            ps[j] = other[0] * A[j][0] / tot
    return out, ps


def complete_faces(sample, trees, info):
    """Expected number of records of every assigned block face (EM)."""
    done = sample.done.to_numpy()
    x = sample.x.to_numpy()
    n = sample.n.to_numpy(float)
    codes, a = np.unique(sample.nta.to_numpy(), return_inverse=True)
    A = len(codes)
    slots, stray = build_slots(sample, trees)
    gap_total, events, sure_pass = np.zeros(A), np.zeros(A), np.zeros(A)
    kind = np.full(len(sample), "", object)
    for pend, gap in slots:
        i = a[pend[0]]
        if gap is None:
            kind[pend] = "end of list"
        elif gap == 0:
            sure_pass[i] += len(pend)
            kind[pend] = "no numbers missing"
        else:
            gap_total[i] += gap
            events[i] += 1
            kind[pend] = "numbers missing" if len(pend) == 1 else "mixed run"
    info["faces_without_inventory"] = pd.Series(kind[~done]).value_counts().to_dict()
    info["stray_gaps"] = stray
    exposure = np.bincount(a[done], n[done], minlength=A) + gap_total + 1e-9

    grp, B = x_group(x), basis(x)
    # rank of the 2005 count among the assigned faces, in four classes
    rank = sample.groupby("nta").x.rank(pct=True).to_numpy()
    rk = np.minimum((rank * 4).astype(int), 3)
    cnt = np.bincount(a, minlength=A)
    any_pass = sure_pass.sum() > 0
    c_pass = (sure_pass + 0.1) / (cnt + 1) if any_pass else np.full(A, 1e-7)
    h_pass = np.ones(4)
    r, y = np.ones(A), np.where(done, n, np.nan)
    haz = fit_hazard(events, exposure)
    beta = None
    lam = np.zeros(len(sample))
    q = np.zeros(len(sample))
    for it in range(12):
        w = np.where(done, (1 - haz[a]) ** (-np.where(done, n, 0)), 0.0)
        obs = done if beta is None else np.ones(len(done), bool)
        yy = y
        ww = w if beta is None else np.ones(len(done))
        for _ in range(4 if beta is None else 1):
            Z = B * r[a][:, None]
            sw = np.sqrt(ww[obs])
            pen = np.sqrt(1e-4) * np.eye(Z.shape[1])
            beta = np.linalg.lstsq(np.r_[Z[obs] * sw[:, None], pen],
                                   np.r_[yy[obs] * sw, np.zeros(len(pen))],
                                   rcond=None)[0]
            g = np.maximum(B @ beta, 1.0)
            top = np.bincount(a[obs], (ww * yy)[obs], minlength=A)
            bot = np.bincount(a[obs], (ww * g)[obs], minlength=A)
            # a weak pull to 1 matters only where almost nothing was observed
            r = (top + 3) / (bot + 3)
        mu = r[a] * g
        tails = []
        for j in range(4):
            s = done & (grp == j)
            if s.sum() < 30:
                s = done
            tails.append(Tail(n[s] / mu[s], w[s]))
        rho = np.clip(c_pass[a] * h_pass[rk], 1e-9, 0.95)
        lost = np.zeros(A)
        y = np.where(done, n, 0.0)
        up = np.zeros(len(done))
        for pend, gap in slots:
            i = a[pend[0]]
            t = [tails[j] for j in grp[pend]]
            hz = max(haz[i], 1e-6)
            y[pend], q[pend] = solve_slot(mu[pend], t, gap, hz, rho[pend])
            if it == 11:
                up[pend] = solve_slot(mu[pend] * 1.1, t, gap, hz, rho[pend])[0]
            lost[i] += (1 - q[pend]).sum() if gap is not None else 0.0
        if it == 11:
            lam = np.where(done, 0.0, np.clip((up - y) / (0.1 * mu), 0, 1))
        if it in (1, 5, 9):
            haz = fit_hazard(np.maximum(lost, events), exposure)
        if any_pass:
            c_pass = (np.bincount(a, q, minlength=A) + 0.02) / (
                np.bincount(a, h_pass[rk], minlength=A) + 1)
            h_pass = (np.bincount(rk, q, minlength=4) + 0.05) / (
                np.bincount(rk, c_pass[a], minlength=4) + 0.05)
            h_pass = h_pass / h_pass.max()
            c_pass = np.minimum(c_pass, 0.95)
    info["sessions_lost"] = float((1 - q[~done]).sum())
    info["faces_passed_over"] = float(q[~done].sum())
    info["ntas_with_faces_passed_over"] = [c for c, v in zip(codes, sure_pass) if v > 0]
    info["loss_risk_per_record"] = float(events.sum() / exposure.sum())
    info["ntas_with_lost_sessions"] = int((events > 0).sum())
    return codes, a, y, lam, beta, haz


# --------------------------------------------------------------------------
# estimation
# --------------------------------------------------------------------------
def block_values(trees, sample):
    live = (trees.status == "Alive").to_numpy()
    d = trees.d.to_numpy()
    ok = live & (d >= 1) & (d <= 60)
    sp = trees.species
    v = pd.DataFrame({
        "block_id": trees.block_id, "n": 1.0, "live": live * 1.0,
        "dead": ~live * 1.0, "diam": np.where(ok, d, 0.0),
        "measured": ok * 1.0, "large": (ok & (d >= 24)) * 1.0,
        "poor": np.where(live & (trees.condition == "Poor"), trees.rw, 0.0),
        "plane": (live & (sp == "Platanus x acerifolia")) * 1.0,
        "oak": (live & sp.str.startswith("Quercus")) * 1.0})
    return v.groupby("block_id")[VARS].sum().reindex(sample.block_id).fillna(0.0)


def shares(V, y, x, a, done, w, A):
    """Expected amount of every variable on the faces without inventory: the
    neighbourhood's amount per record, adjusted for the count of records and
    the 2005 count with slopes fitted over the season."""
    n = V[:, 0]
    use = done & (n > 0)
    Z = np.column_stack([np.log(np.maximum(y, 1)), np.log1p(x), x == 0])
    ww = np.where(use, n * w, 0.0)
    tot = np.bincount(a, ww, minlength=A)
    all_ = ww.sum()
    zall = (ww[:, None] * Z).sum(0) / all_
    zbar = np.column_stack([(np.bincount(a, ww * Z[:, j], minlength=A)
                             + 20 * zall[j]) / (tot + 20) for j in range(3)])
    Zc = Z - zbar[a]
    out = V.copy()
    for k in range(1, V.shape[1]):
        p = np.where(use, V[:, k] / np.maximum(n, 1), 0.0)
        pall = (ww * p).sum() / all_
        pbar = (np.bincount(a, ww * p, minlength=A) + 20 * pall) / (tot + 20)
        s = np.sqrt(ww[use])
        b = np.linalg.lstsq(Zc[use] * s[:, None], (p - pbar[a])[use] * s, rcond=None)[0]
        hat = pbar[a] + Zc @ b
        hat = np.maximum(hat, 0.2 * pbar[a])
        out[:, k] = np.where(done, V[:, k], hat * y)
    out[:, 0] = y
    return out


def estimate(frame, sample, trees, info=None):
    info = {} if info is None else info
    trees = drop_second_uploads(trees, info)
    sample = sample.copy()
    trees = trees.merge(sample[["block_id", "nta"]], on="block_id")
    trees = trees.sort_values(["block_id", "tree_id"]).reset_index(drop=True)
    trees["d"] = detect_units(trees, info)
    trees["rw"] = rating_weights(trees, info)
    bad = (trees.status == "Alive") & ~trees.d.between(1, 60)
    info["live_without_usable_diameter"] = int(bad.sum())
    pi = detect_stage1(frame, sample, info)

    BV = block_values(trees, sample)
    sample["n"] = BV["n"].to_numpy()
    sample["done"] = ((sample.disposition == "completed") | (sample.n > 0)).to_numpy()
    codes, a, y, lam, beta, haz = complete_faces(sample, trees, info)
    A, done, x = len(codes), sample.done.to_numpy(), sample.x.to_numpy()
    w = np.where(done, (1 - haz[a]) ** (-sample.n.to_numpy()), 0.0)
    V = shares(BV.to_numpy(float), y, x, a, done, w, A)
    info["assignment_z"] = assignment_check(frame, sample)

    # expected amount per face given the 2005 count, g(x), for each variable
    fx = frame.x.to_numpy()
    g_s, g_f = np.maximum(basis(x) @ beta, 1), np.maximum(basis(fx) @ beta, 1)
    lx, knots = np.log1p(x), np.log1p([0.0, 2.0, 6.0, 12.0, 25.0])
    near = np.abs(lx[:, None] - knots).argmin(1)
    fcode = frame.nta.to_numpy()
    ucodes, fa = np.unique(fcode, return_inverse=True)
    pos = np.searchsorted(ucodes, codes)
    K = len(VARS)
    GS, GU = np.zeros((len(x), K)), np.zeros((len(ucodes), K))
    for k in range(K):
        den = np.bincount(near, V[:, 0], minlength=5)
        num = np.bincount(near, V[:, k], minlength=5)
        tot = num.sum() / den.sum()
        s = (num + 30 * tot) / (den + 30)
        GS[:, k] = g_s * np.interp(lx, knots, s)
        GU[:, k] = np.bincount(fa, g_f * np.interp(np.log1p(fx), knots, s))
    N = np.bincount(fa)[pos]
    Ga = GU[pos]
    sumV = np.array([np.bincount(a, V[:, k], minlength=A) for k in range(K)]).T
    sumG = np.array([np.bincount(a, GS[:, k], minlength=A) for k in range(K)]).T
    R = sumV / np.maximum(sumG, 1e-9)
    T = R * Ga                                             # neighbourhood totals

    bor = sample.groupby("nta").borough.first().reindex(codes).to_numpy()
    ubor = frame.groupby("nta").borough.first().reindex(ucodes).to_numpy()
    p = np.array([pi[c] for c in codes])
    boroughs = np.unique(bor)
    W = np.ones((A, K))                                    # weight of each total
    Rb = np.zeros((len(boroughs), K))
    chosen = np.isin(ucodes, codes)
    for j, b in enumerate(boroughs):
        s = bor == b
        out = GU[(ubor == b) & ~chosen].sum(0)
        v = 1 / p[s] - 1
        if v.sum() <= 0:
            v = np.ones(s.sum())
        Rb[j] = (v[:, None] * T[s]).sum(0) / np.maximum((v[:, None] * Ga[s]).sum(0), 1e-9)
        W[s] += v[:, None] * out / np.maximum((v[:, None] * Ga[s]).sum(0), 1e-9)
    jb = np.searchsorted(boroughs, bor)
    total = (W * T).sum(0)

    # ---------------- variance by linearisation --------------------------
    # face level: score of a face, information of a neighbourhood
    f = np.bincount(a, done, minlength=A) / N
    info_g = np.array([np.bincount(a, GS[:, k] * (1 - lam), minlength=A)
                       for k in range(K)]).T
    m = np.maximum(np.bincount(a, done, minlength=A), 2)
    S = (V - R[a] * GS) * (Ga / np.maximum(info_g, 1e-9))[a]

    def interval(coef, est, mask=None):
        c = np.asarray(coef, float)
        keep = np.ones(A, bool) if mask is None else mask
        # second stage
        e = S @ c
        v2 = np.bincount(a, e ** 2, minlength=A) * m / (m - 1) * np.maximum(1 - f, 0)
        wa = 1 / p
        var, df = 0.0, 0.0
        E1 = (T - Rb[jb] * Ga) @ c
        for j in range(len(boroughs)):
            s = (jb == j) & keep
            if not s.any():
                continue
            part2 = (wa[s] * v2[s]).sum()
            r_ = s & (p < 1)
            k = r_.sum()
            part1 = 0.0
            if k > 1:
                part1 = k / (k - 1) * ((1 - p[r_]) * (E1[r_] / p[r_]) ** 2).sum()
                df += part1 ** 2 / (k - 1)
            var += part1 + part2
            df += part2 ** 2 / (30 * s.sum())
        df = max(var ** 2 / df, 4) if df > 0 else 100
        half = stats.t.ppf(0.975, df) * np.sqrt(var)
        return est, half, np.sqrt(var), df

    ix = {v: k for k, v in enumerate(VARS)}

    def unit(**kw):
        c = np.zeros(K)
        for k_, v_ in kw.items():
            c[ix[k_]] = v_
        return c

    res = {}
    for name, v in (("live_trees", "live"), ("dead_and_stumps", "dead"),
                    ("large_trees", "large"), ("planetree_live", "plane")):
        res[name] = interval(unit(**{v: 1}), total[ix[v]])
    man = bor == "Manhattan"
    est = float((W * T)[man, ix["live"]].sum())
    res["manhattan_live"] = interval(unit(live=1), est, man)
    for name, u, l, mult in (("mean_dbh_in", "diam", "measured", 1.0),
                             ("poor_condition_pct", "poor", "live", 100.0),
                             ("oak_pct", "oak", "live", 100.0)):
        q = total[ix[u]] / total[ix[l]]
        res[name] = interval(unit(**{u: mult / total[ix[l]],
                                     l: -mult * q / total[ix[l]]}), mult * q)
    out = {}
    for name in QUANTITIES:
        est, half, se, df = res[name]
        # symmetric on the log scale: every quantity is positive
        rel = half / est if est > 0 else 0.0
        out[name] = (est, est * np.exp(-rel), est * np.exp(rel)) if est > 0 else (
            0.0, 0.0, half)
    info["detail"] = {k: (v[0], v[2], v[3]) for k, v in res.items()}
    return out


def assignment_check(frame, sample):
    """Departure 2: standardised mean rank of the 2005 counts of the assigned
    faces among all faces of the neighbourhood (below zero: few trees)."""
    rk = frame.groupby("nta").x.rank(pct=True)
    d = pd.DataFrame({"nta": frame.nta, "r": rk})
    g = d.groupby("nta").r.agg(["mean", "var", "size"])
    s = pd.Series(rk.to_numpy(), index=frame.block_id).reindex(sample.block_id)
    q = s.groupby(sample.nta.to_numpy()).agg(["mean", "size"])
    g = g.reindex(q.index)
    se = np.sqrt(g["var"] / q["size"] * (1 - q["size"] / g["size"]).clip(lower=0))
    return ((q["mean"] - g["mean"]) / se.where(se > 0)).fillna(0.0)


# --------------------------------------------------------------------------
def write(out, path):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write("quantity,estimate,ci_low,ci_high\n")
        for q in QUANTITIES:
            e, lo, hi = (round(float(v), 6) for v in out[q])
            lo, hi = min(lo, e), max(hi, e)
            fh.write(f"{q},{e:.6f},{lo:.6f},{hi:.6f}\n")


def main():
    season_dir, out_csv = sys.argv[1], sys.argv[2]
    info = {}
    out = estimate(*load(season_dir), info)
    write(out, out_csv)
    if os.environ.get("SEASON_REPORT"):
        for k, v in info.items():
            if k == "assignment_z":
                v = v.describe().round(3).to_dict()
            print(k, v, sep=": ", file=sys.stderr)


if __name__ == "__main__":
    main()
