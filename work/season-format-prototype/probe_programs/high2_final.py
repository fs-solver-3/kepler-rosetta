#!/usr/bin/env python3
"""Street-tree sample inventory: season files -> eight population estimates.

Usage: python3 estimate.py SEASON_DIR OUT_CSV
See METHODS.md for the reasoning behind each step.
"""
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

N_SELECT = {'Manhattan': 16, 'Bronx': 20, 'Brooklyn': 28, 'Queens': 32, 'Staten Island': 12}
QUANTITIES = ['live_trees', 'dead_and_stumps', 'mean_dbh_in', 'large_trees',
              'poor_condition_pct', 'planetree_live', 'manhattan_live', 'oak_pct']
UNITS = np.array([1.0, np.pi, 2.54])
UNIT_NAMES = ['inches', 'circumference', 'centimetres']
# block-level variables
VARS = ['m', 'live', 'dead', 'nd', 'sd', 'large', 'poor', 'plane', 'oak']
IX = {v: i for i, v in enumerate(VARS)}
# how far a neighbourhood's departure from the common curve scales with the curve
# (0 = same at every trees_2005, 1 = proportional to the curve)
THETA = np.array([.6, .6, .6, .6, .8, .9, .9, 1., .9])
BOROUGH_RIDGE = 8000.0   # shrinkage of the borough-specific part of the slope
# prior weight in the smoothing over adjacent neighbourhoods (inf = no smoothing)
SPATIAL = np.array([100, 100, np.inf, 100, 30, 15, np.inf, 40, 60])
# neighbourhood-specific variation of the slope on trees_2005, as a share of the slope
SLOPE_CV = np.array([.12, .12, .3, .12, .15, .3, .2, .2, .5])
HAZ_PRIOR = 100.0   # prior records in the shrinkage of the session-loss rate


# ------------------------------------------------------------------ reading
def read_season(d):
    f = pd.read_csv(os.path.join(d, 'frame_blocks.csv'), dtype={'nta': str, 'borough': str}, keep_default_na=False)
    s = pd.read_csv(os.path.join(d, 'sample_blocks.csv'), dtype={'nta': str, 'borough': str}, keep_default_na=False)
    t = pd.read_csv(os.path.join(d, 'trees.csv'), dtype={'species': str, 'condition': str, 'status': str},
                    keep_default_na=False)
    return f, s, t


# ------------------------------------------------------------------ stage 1
def stage1_probabilities(f, s, log):
    """Which size measure reproduces the selected set, and the inclusion probabilities under it."""
    g = f.groupby('nta').agg(borough=('borough', 'first'), blocks=('trees_2005', 'size'), trees=('trees_2005', 'sum'))
    sel = set(s.nta)
    out, score = {}, {}
    for c in ('trees', 'blocks'):
        pi = pd.Series(0.0, index=g.index)
        sc = 0.0
        bad = 0
        for b, gb in g.groupby('borough'):
            z = gb[c].astype(float).sort_index()
            chosen = [x for x in z.index if x in sel]
            k = N_SELECT.get(b, len(chosen))
            if k != len(chosen):
                k = len(chosen)
            cert = []
            while k > 0 and len(z):
                q = z[z >= z.sum() / k]
                if not len(q):
                    break
                cert += list(q.index)
                z = z.drop(q.index)
                k -= len(q)
            pi[cert] = 1.0
            miss = sum(x not in sel for x in cert)
            if k > 0 and len(z):
                step = z.sum() / k
                pi[z.index] = z / step
                hi = z.cumsum()
                lo = hi - z
                rest = [x for x in z.index if x in sel]
                if miss == 0 and len(rest) == k:
                    j = np.arange(k) * step
                    a = max(0.0, (lo[rest].values - j).max())
                    e = min(step, (hi[rest].values - j).min())
                    if e > a - 1e-6:
                        sc += np.log(max(e - a, 1e-6) / step)
                    else:
                        bad += 1
                else:
                    bad += 1
            elif miss:
                bad += 1
        out[c], score[c] = pi, (-bad, sc)
        log.append(f'stage 1 size={c}: boroughs whose selection cannot arise = {bad}, log-likelihood {sc:.1f}')
    best = 'trees' if score['trees'] >= score['blocks'] else 'blocks'
    log.append(f'stage 1: size measure used = {best}')
    pi = out[best].copy()
    # safety: a selected neighbourhood always has a usable probability
    pi[pi <= 0] = 1e-3
    return pi.clip(upper=1.0), best


# ------------------------------------------------------------------ diameters
def detect_units(t, log):
    """Unit of the diameter entries of each neighbourhood (index into UNITS)."""
    al = t[t.status == 'Alive']
    codes, names = pd.factorize(al.nta)
    e = al.dbh_in.values.astype(float)
    rated = (al.condition != '').values
    nn = len(names)
    LR = np.zeros((nn, 3))
    D = [np.rint(e / u) for u in UNITS]
    share = 0.18
    for it in range(4):
        LR[:] = 0
        for j in range(3):
            big = (D[j] >= 18) & (D[j] <= 60)
            ll = np.where(big, np.where(rated, 0.0, np.log(1e-3)), np.where(rated, np.log(share), np.log(1 - share)))
            LR[:, j] = np.bincount(codes, ll, nn)
        if it == 0:
            u = LR.argmax(1)
        # distribution of diameters over all neighbourhoods as evidence, tempered for clustering
        d = np.choose(u[codes], D)
        h = np.bincount(np.clip(d, 0, 70).astype(int), minlength=71) + 0.0
        h = np.convolve(np.r_[h[:1], h, h[-1:]], [.25, .5, .25], 'same')[1:-1] + 0.5
        h /= h.sum()
        LD = np.zeros((nn, 3))
        for j in range(3):
            pe = h[np.clip(D[j], 0, 70).astype(int)] / UNITS[j]
            LD[:, j] = np.bincount(codes, np.log(pe), nn)
        u = (LR + 0.25 * LD).argmax(1)
        d = np.choose(u[codes], D)
        o = ~((d >= 18) & (d <= 60))
        share = float(np.clip(rated[o].mean() if o.any() else .2, .05, .5))
    tot = np.sort(LR + 0.25 * LD, axis=1)
    for j in (1, 2):
        w = [names[i] for i in np.where(u == j)[0]]
        log.append(f'diameters entered as {UNIT_NAMES[j]}: {len(w)} neighbourhoods {w}')
    log.append(f'smallest log-likelihood margin of a unit decision: {(tot[:, 2] - tot[:, 1]).min():.1f}')
    return {n: u[i] for i, n in enumerate(names)}


# ------------------------------------------------------------------ helpers
BOROUGHS = list(N_SELECT)


def basis(x, borough):
    x = np.asarray(x, float)
    borough = np.asarray(borough, dtype=object)
    x40 = np.minimum(x, 40)
    return np.column_stack([x == 0, np.sqrt(x), x40] + [x40 * (borough == b) for b in BOROUGHS]).astype(float)


def adjacency(f):
    """Strength of contact of neighbourhoods: block identifiers run through the streets, so
    neighbourhoods whose identifiers alternate share a border."""
    f = f.sort_values('block_id')
    names = np.array(sorted(f.nta.unique()))
    c = np.searchsorted(names, f.nta.values.astype(str))
    o = pd.factorize(f.borough)[0]
    W = np.zeros((len(names), len(names)))
    for lag in range(1, 6):
        a, b = c[:-lag], c[lag:]
        k = (a != b) & (o[:-lag] == o[lag:])
        np.add.at(W, (a[k], b[k]), 1)
    W = W + W.T
    return names, np.where(W >= 8, np.sqrt(W), 0.0)


def gsum(code, a, n):
    a = np.asarray(a, float)
    if a.ndim == 1:
        return np.bincount(code, a, n)
    return np.column_stack([np.bincount(code, a[:, j], n) for j in range(a.shape[1])])


class Curves:
    """Common within-neighbourhood curve on trees_2005 plus one effect per neighbourhood."""

    def __init__(self, H, Y, w, code, n):
        sw = gsum(code, w, n)
        sw1 = np.maximum(sw, 1e-9)[:, None]
        Hc = H - (gsum(code, H * w[:, None], n) / sw1)[code]
        XtX = Hc.T @ (Hc * w[:, None])
        XtX += np.diag([1e-3] * 3 + [BOROUGH_RIDGE] * (H.shape[1] - 3))
        self.inv = np.linalg.inv(XtX)
        W = w.sum()
        self.level = np.maximum((Y * w[:, None]).sum(0) / W, 1e-9)
        self.w, self.code, self.n, self.Hc = w, code, n, Hc

        def centred(A):
            return A - (gsum(code, A * w[:, None], n) / sw1)[code]
        part = np.zeros_like(Y)                  # neighbourhood effect times its profile
        for it in range(3):
            Yc = centred(Y - part)
            self.beta = self.inv @ (Hc.T @ (Yc * w[:, None]))
            self.icpt = ((Y - H @ self.beta) * w[:, None]).sum(0) / W
            q = self.profile(H)
            self.den = np.maximum(gsum(code, q * w[:, None], n), 1e-9)
            self.res = Y - self.g(H)
            self.u = gsum(code, self.res * w[:, None], n) / self.den
            part = self.u[code] * q
        self.E = centred(self.res - part)

    def g(self, H):
        return self.icpt + H @ self.beta

    def profile(self, H):
        return 1 - THETA + THETA * np.maximum(self.g(H), 0) / self.level


# ------------------------------------------------------------------ sessions
class Ledger:
    """Runs of not-completed block faces between completed ones, with the count of unused numbers."""

    def __init__(self, b):
        # b: assigned blocks in order of nta, block_id, with columns nc (code), m, first, last
        self.runs = []       # (indices, gap or None when nothing follows)
        self.odd = 0
        nc, comp, fi, la = b.nc.values, b.comp.values, b['first'].values, b['last'].values
        pend, last = [], 0
        for i in range(len(b)):
            if i and nc[i] != nc[i - 1]:
                if pend:
                    self.runs.append((pend, None))
                pend, last = [], 0
            if not comp[i]:
                pend.append(i)
            elif fi[i] == fi[i]:
                gap = int(fi[i]) - last - 1
                if pend:
                    self.runs.append((pend, max(gap, 0)))
                elif gap:
                    self.odd += 1
                pend, last = [], int(la[i])
        if pend:
            self.runs.append((pend, None))


def impute_sessions(b, H, led, log):
    """For each not-completed block: probability that a session was opened and lost, and
    the expected number of tree records on it given that."""
    n = b.nc.max() + 1
    comp = b.comp.values
    m = np.where(comp, b.m.values, 0.0)
    x = b.trees_2005.values
    cls = np.digitize(x, [1, 4, 9])
    code = b.nc.values
    N = len(b)
    med = b.groupby('nc').trees_2005.transform('median').values
    hi = (x > med).astype(int)
    pl = np.where(comp, 0.0, 1.0)        # P(lost session)
    klost = np.zeros(N)                  # records known to have been used
    zero = [i for r, g in led.runs if g == 0 for i in r]
    pl[zero] = 0.0
    single = [(r[0], g) for r, g in led.runs if g and len(r) == 1]
    mh = np.where(comp, m, 0.0)
    L = gsum(code, pl, n)
    p0 = max(pl.sum(), 0.5) / max(m.sum() * 1.1, 1.0)
    p = np.full(n, p0)
    mh[~comp] = 8.0
    npas0 = len(zero)
    apass = np.where(hi, .3, .1) * (npas0 > 0) + 1e-4
    for it in range(8):
        w = np.where(comp, 1.0, pl)
        if it == 0:
            wc = np.where(comp, np.minimum((1 - p[code]) ** (-m), 10), 0.0)
            cur = Curves(H[comp], m[comp][:, None], wc[comp], code[comp], n)
        else:
            k = w > 1e-6
            cur = Curves(H[k], mh[k][:, None], w[k], code[k], n)
        mu = np.maximum(cur.g(H)[:, 0] + cur.u[code, 0] * cur.profile(H)[:, 0], 1.5)
        rho = m / mu
        W = np.minimum((1 - p[code]) ** (-m), 20)
        don = {}
        for c in range(4):
            k = comp & (cls == c)
            if k.sum() < 25:
                k = comp
            don[c] = (rho[k], W[k])
        new_pl, new_mh, new_k = pl.copy(), mh.copy(), klost.copy()
        for run, gap in led.runs:
            if gap == 0:
                continue
            S, EM, PO = [], [], []
            for i in run:
                r, ww = don[cls[i]]
                md = np.maximum(np.rint(r * mu[i]), 1.0)
                pi_ = p[code[i]]
                if gap is None:
                    lw = ww * (1 - (1 - pi_) ** md)
                    S.append(lw.sum() / ww.sum())
                    EM.append((lw * md).sum() / max(lw.sum(), 1e-12))
                    # expected number used before the loss, for the exposure
                    PO.append(min(EM[-1], 1 / max(pi_, 1e-6)) / 2)
                else:
                    md_i = md.astype(int)
                    top = max(int(md_i.max()), gap) + 2
                    c0 = np.bincount(md_i, ww, top + 1)
                    c1 = np.bincount(md_i, ww * md, top + 1)
                    s0 = c0[::-1].cumsum()[::-1] + 1e-4 * ww.sum() * .8 ** np.arange(top + 1)
                    s1 = c1[::-1].cumsum()[::-1] + 1e-4 * ww.sum() * .8 ** np.arange(top + 1) * (np.arange(top + 1) + 1.5)
                    kk = np.arange(gap + 1)
                    dens = s0[kk] / ww.sum() * pi_ * (1 - pi_) ** (kk - 1.0)
                    dens[0] = 0
                    S.append(dens)
                    EM.append(s1[kk] / s0[kk])
            if gap is None:
                for a, i in enumerate(run):
                    q = (1 - apass[i]) * S[a]
                    new_pl[i] = q / (q + apass[i])
                    new_mh[i] = EM[a]
                    new_k[i] = PO[a]
                continue
            # forward and backward convolution over the run
            f = [None] * (len(run) + 1)
            f[0] = np.zeros(gap + 1)
            f[0][0] = 1
            mix = []
            for a, i in enumerate(run):
                v = (1 - apass[i]) * S[a]
                v = v.copy()
                v[0] = apass[i]
                mix.append(v)
                f[a + 1] = np.convolve(f[a], v)[:gap + 1]
            bk = np.zeros(gap + 1)
            bk[0] = 1
            for a in range(len(run) - 1, -1, -1):
                i = run[a]
                oth = np.convolve(f[a], bk)[:gap + 1]
                post = mix[a] * oth[::-1]
                tot = post.sum()
                if tot <= 0:
                    post = np.zeros(gap + 1)
                    post[min(gap, max(1, gap // len(run)))] = 1
                    tot = 1.0
                post = post / tot
                q = 1 - post[0]
                new_pl[i] = q
                if q > 1e-9:
                    new_mh[i] = (post[1:] * EM[a][1:]).sum() / q
                    new_k[i] = (post * np.arange(gap + 1)).sum() / q
                bk = np.convolve(bk, mix[a])[:gap + 1]
        pl, mh, klost = new_pl, new_mh, new_k
        # rates
        L = gsum(code, np.where(comp, 0, pl), n)
        Ex = gsum(code, np.where(comp, m, pl * klost), n)
        pbar = L.sum() / max(Ex.sum(), 1.0)
        p = np.clip((L + HAZ_PRIOR * pbar) / (Ex + HAZ_PRIOR), 1e-7, .5)
        ps = np.where(comp, 0, 1 - pl)
        for h in (0, 1):
            k = hi == h
            A = gsum(code[k], ps[k], n)
            B = gsum(code[k], np.ones(k.sum()), n)
            a0 = A.sum() / max(B.sum(), 1)
            apass[k] = np.clip((A + 1.0 * a0) / (B + 1.0), 1e-5, .98)[code[k]]
    npass = float(np.where(comp, 0, 1 - pl).sum())
    log.append(f'not-completed block faces: {int((~comp).sum())}; attributed to lost sessions {pl[~comp].sum():.1f}, '
               f'to block faces passed over {npass:.1f} (certain: {npas0})')
    log.append(f'loss rate per record {pbar:.4f}; breaks in the running numbers without a not-completed block: {led.odd}')
    PA = gsum(code, ps, n)
    return pl, mh, PA


# ------------------------------------------------------------------ main estimator
def estimate(f, s, t, log=None):
    log = [] if log is None else log
    # --- duplicated uploads
    n0 = len(t)
    t = t.drop_duplicates('tree_id', keep='first')
    log.append(f'records removed as second uploads: {n0 - len(t)}')
    f = f.drop_duplicates('block_id')
    s = s.drop_duplicates('block_id')
    fx = f.set_index('block_id')
    b = s[['block_id', 'disposition']].join(fx[['borough', 'nta', 'trees_2005']], on='block_id')
    b = b.dropna(subset=['nta']).sort_values(['nta', 'block_id']).reset_index(drop=True)
    t = t[t.block_id.isin(set(b.block_id))]
    t = t.assign(nta=t.block_id.map(fx.nta))
    pi_all, size_used = stage1_probabilities(f, b, log)

    # --- diameters
    unit = detect_units(t, log)
    ucode = t.nta.map(unit).fillna(0).astype(int).values
    d = np.rint(t.dbh_in.values / UNITS[ucode])
    alive = (t.status == 'Alive').values
    good = alive & (d >= 1) & (d <= 60)
    log.append(f'live trees without a usable diameter: {int((alive & ~good).sum())}')
    big = alive & (d >= 18) & (d <= 60)
    rated = alive & (t.condition != '').values
    oth = alive & ~big
    # --- rating fraction, checked on the ordered list
    o = np.lexsort((t.tree_id.values, t.block_id.values))
    lst = rated[o][oth[o]]
    pos = np.where(lst)[0]
    step = np.diff(pos)
    if len(step):
        v, c = np.unique(step, return_counts=True)
        log.append(f'rated trees in the list of other live trees: {len(pos)} of {len(lst)}, usual spacing {v[c.argmax()]} '
                   f'in {c.max() / len(step):.4f} of the steps')
    log.append(f'live trees of 18-60 in without a rating: {int((big & ~rated).sum())} of {int(big.sum())}')
    kw = len(lst) / max(len(pos), 1)
    kb = big.sum() / max((big & rated).sum(), 1)
    poor = np.where(rated & (t.condition == 'Poor').values, np.where(big, kb, kw), 0.0)
    sp = t.species
    B = pd.DataFrame({'block_id': t.block_id.values, 'm': 1.0, 'live': alive * 1.0, 'dead': (~alive) * 1.0,
                      'nd': good * 1.0, 'sd': np.where(good, d, 0.0), 'large': (good & (d >= 24)) * 1.0, 'poor': poor,
                      'plane': (alive & (sp == 'Platanus x acerifolia').values) * 1.0,
                      'oak': (alive & sp.str.startswith('Quercus').values.astype(bool)) * 1.0,
                      'ro': (rated & oth & (t.condition == 'Poor').values) * 1.0,
                      'rn': (t.tree_id.values % 10000).astype(float)})
    g = B.groupby('block_id')
    Y = g[VARS + ['ro']].sum()
    Y['first'], Y['last'] = g.rn.min(), g.rn.max()
    b = b.join(Y, on='block_id')
    b['comp'] = (b.disposition == 'completed').values | b.m.notna().values
    b[VARS + ['ro']] = b[VARS + ['ro']].fillna(0.0)
    names = sorted(b.nta.unique())
    ncode = {k: i for i, k in enumerate(names)}
    b['nc'] = b.nta.map(ncode)
    n = len(names)
    H = basis(b.trees_2005.values, b.borough.values)
    code = b.nc.values
    comp = b.comp.values

    # --- block draw check
    fr = f[f.nta.isin(ncode)]
    fc = fr.nta.map(ncode).values
    rk = fr.groupby('nta').trees_2005.rank().values
    Nn = np.bincount(fc, minlength=n).astype(float)
    rs = pd.Series(rk, index=fr.block_id.values)
    ra = np.bincount(code, rs[b.block_id.values].values, n)
    na = np.bincount(code, minlength=n).astype(float)
    mr, vr = np.bincount(fc, rk, n) / Nn, np.bincount(fc, rk ** 2, n) / Nn
    vr = (vr - mr ** 2) * (Nn / np.maximum(Nn - 1, 1))
    z = (ra / na - mr) / np.sqrt(np.maximum(vr / na * (1 - na / Nn), 1e-9))
    z[na >= Nn] = 0
    log.append(f'neighbourhoods whose assigned block faces have too few 2005 trees for a random draw (z < -3): '
               f'{[names[i] for i in np.where(z < -3)[0]]}; mean z {z.mean():.2f}')

    # --- not-completed block faces
    led = Ledger(b)
    pl, mh, PA = impute_sessions(b, H, led, log)
    log.append(f'neighbourhoods with block faces passed over (expected number above 1.5): '
               f'{[names[i] for i in np.where(PA > 1.5)[0]]}')

    # --- composition of the lost sessions given their size
    Yv = b[VARS].values.copy()
    ex = np.column_stack([np.ones(len(b)), np.minimum(b.trees_2005.values, 40)])

    def size_reg(mm):
        return np.column_stack([mm, ex, mm * (b.trees_2005.values == 0)])
    Zc = size_reg(b.m.values)[comp]
    ww = 1 / np.maximum(b.m.values[comp], 1.0)
    co = np.linalg.lstsq(Zc * np.sqrt(ww)[:, None], Yv[comp] * np.sqrt(ww)[:, None], rcond=None)[0]
    mm = np.where(comp, b.m.values, mh)
    R = size_reg(mm) @ co
    base = Yv[comp].sum(0) / max(Yv[comp][:, 0].sum(), 1)
    R = np.maximum(R, 0.2 * mm[:, None] * base)
    num = gsum(code[comp], Yv[comp], n)
    den = gsum(code[comp], R[comp], n)
    prior = 20 * base                 # twenty trees of the common composition
    ratio = (num + prior) / (den + prior)
    Yv[~comp] = (R * ratio[code])[~comp]
    Yv[~comp, 0] = mh[~comp]
    Yv[~comp, 1] = np.maximum(mh[~comp] - Yv[~comp, 2], 0)

    # --- totals of the sampled neighbourhoods
    w = np.where(comp, 1.0, pl)
    k = w > 1e-6
    cur = Curves(H[k], Yv[k], w[k], code[k], n)
    HU = basis(fr.trees_2005.values, fr.borough.values)
    gU = gsum(fc, cur.g(HU), n)
    qU = gsum(fc, cur.profile(HU), n)
    T = gU + cur.u * qU                                 # neighbourhood totals, n x V
    # within-neighbourhood variance pieces (block-level residuals)
    rb = cur.res - cur.u[code[k]] * cur.profile(H[k])
    ck, wk = code[k], w[k]
    isc = comp[k]
    ncomp = np.maximum(np.bincount(ck, isc * 1.0, n), 2.0)
    sampled = np.bincount(ck, wk, n)
    # lost sessions are longer than completed ones and borrow the composition of the latter
    mall = np.bincount(ck, wk * Yv[k][:, 0], n)
    mcom = np.maximum(np.bincount(ck, isc * Yv[k][:, 0], n), 1.0)
    amp = np.maximum(mall / mcom * ncomp / sampled, 1.0) ** 2
    rate_var = np.bincount(code, b.ro.values, n) * kw * (kw - 1)
    slope = SLOPE_CV * (gU - gsum(ck, cur.g(H[k]) * wk[:, None], n) / sampled[:, None] * Nn[:, None])

    # --- expansion to the boroughs
    G = f.groupby('nta').agg(borough=('borough', 'first'), N=('trees_2005', 'size'), X=('trees_2005', 'sum'))
    G['pi'] = pi_all.reindex(G.index)
    gall = pd.DataFrame(cur.g(basis(f.trees_2005.values, f.borough.values)), index=f.nta.values).groupby(level=0).sum().reindex(G.index).values
    S = G.loc[names]
    Ns, Xs, ps = S.N.values.astype(float), S.X.values.astype(float), S.pi.values
    ws = 1 / ps
    bor = sorted(G.borough.unique())
    bs = pd.Categorical(S.borough, categories=bor).codes
    ba = pd.Categorical(G.borough, categories=bor).codes
    cert = ps > 1 - 1e-9
    D = T - gU                                          # difference from the curve
    # one slope for all boroughs on the neighbourhood's mean trees_2005
    nonc = ~cert
    wr = 1.0 / Ns ** 2
    Xb = np.column_stack([(bs == j) * Ns for j in range(len(bor))] + [Xs])
    bb = np.linalg.lstsq(Xb * np.sqrt(wr)[:, None], D * np.sqrt(wr)[:, None], rcond=None)[0]
    gam = bb[-1]
    Ds = D - Xs[:, None] * gam
    # part of the remaining difference shared with adjacent sampled neighbourhoods; a sampled
    # neighbourhood never contributes to its own prediction
    an, W = adjacency(f)
    ia = np.searchsorted(an, np.array(names))
    dev = Ds / Ns[:, None]
    for j in range(len(bor)):
        dev[bs == j] -= dev[bs == j].mean(0)
    Wa = W[:, ia]
    smooth = (Wa @ dev) / (Wa.sum(1)[:, None] + SPATIAL)
    smooth = pd.DataFrame(smooth, index=an).reindex(G.index).values * G.N.values[:, None]
    Ds = Ds - pd.DataFrame(smooth, index=G.index).loc[names].values
    est = np.zeros((len(bor), len(VARS)))
    E = np.zeros_like(D)
    fac = np.zeros(n)
    Lw = np.zeros(n)                                    # final weight of each neighbourhood total
    isS = np.isin(G.index.values, names)
    Ga, Gpi, GN, GX = G.index.values, G.pi.values, G.N.values.astype(float), G.X.values.astype(float)
    for j in range(len(bor)):
        c = (bs == j) & cert
        q = (bs == j) & nonc
        un = (ba == j) & ~(isS & (Gpi > 1 - 1e-9))
        est[j] += T[c].sum(0)
        Lw[c] = 1
        if un.any() and q.any():
            hat = (ws[q, None] * Ds[q]).sum(0) / (ws[q] * Ns[q]).sum()
            est[j] += (gall[un] + smooth[un]).sum(0) + GX[un].sum() * gam + GN[un].sum() * hat
            E[q] = Ds[q] - Ns[q, None] * hat
            ratio_w = GN[un].sum() / (ws[q] * Ns[q]).sum()
            Lw[q] = ws[q] * ratio_w
            nq = q.sum()
            fac[q] = nq / max(nq - 1.0, 1.0) * (1 - ps[q])
        elif un.any():
            est[j] += gall[un].sum(0) + GX[un].sum() * gam
    ndf = max((nonc).sum() - len(bor) - 1, 5)
    fac *= (ndf + 1) / ndf
    tot = est.sum(0)

    # --- sensitivity of the totals to the common curve (unbalanced samples)
    # (the pooled intercept follows the slopes, hence the centring at the pooled mean)
    hbar = (H[k] * wk[:, None]).sum(0) / wk.sum()
    hA = gsum(ck, (H[k] - hbar) * wk[:, None], n)
    hN = gsum(fc, HU - hbar, n)

    def curve_sens(v, inb):
        hu = hA / cur.den[:, [v]] * qU[:, [v]]
        return ((Lw * inb)[:, None] * (hN - hu)).sum(0)

    def variance(coef, jset=None):
        jset = range(len(bor)) if jset is None else jset
        inb = np.isin(bs, list(jset))
        e = (E @ coef) * Lw * inb
        v1 = (fac * e ** 2).sum()
        r = rb @ coef
        s2 = np.bincount(ck, isc * r ** 2, n) / np.maximum(ncomp - 1, 1)
        v2 = Ns ** 2 * s2 / ncomp * amp * np.maximum(1 - ncomp / Ns, 0) + (slope @ coef) ** 2
        # part of the every-kth rating noise that the finite-population factors above take out
        v2 = v2 + coef[IX['poor']] ** 2 * rate_var * (Ns / sampled) ** 2 * sampled / Ns
        v2t = (Lw * v2 * inb).sum()
        # curve
        infl = np.zeros(len(ck))
        for i in np.flatnonzero(coef):
            sens = curve_sens(i, inb) @ cur.inv
            infl += coef[i] * (cur.Hc @ sens) * cur.E[:, i] * wk
        # mean of the block-level and the neighbourhood-level version: slopes differ between
        # neighbourhoods, but part of that difference cancels in the totals
        v3 = 0.5 * (infl ** 2).sum() + 0.5 * (np.bincount(ck, infl, n) ** 2).sum()
        c4 = fac * e ** 2
        df = (v1 + v2t) ** 2 / max((c4 ** 2).sum() + ((Lw * v2 * inb) ** 2 / 30).sum(), 1e-300)
        return v1 + v2t + v3, df

    def unitv(**kw_):
        c = np.zeros(len(VARS))
        for a, val in kw_.items():
            c[IX[a]] = val
        return c
    res = {}

    def add(name, value, coef, scale=1.0, jset=None, cap=None):
        v, df = variance(coef, jset)
        se = np.sqrt(max(v, 0)) * scale
        q = stats.t.ppf(.975, np.clip(df, 8, 200))
        rel = se / value if value > 0 else 0
        if value > 0 and rel < 1:
            lo, up = value - q * se, value + q * se
        else:
            lo, up = 0.0, value + q * se
        lo = max(lo, 0.0)
        if cap is not None:
            up = min(up, cap)
        res[name] = (value, min(lo, value), max(up, value), se, df)
    add('live_trees', tot[IX['live']], unitv(live=1))
    add('dead_and_stumps', max(tot[IX['dead']], 0), unitv(dead=1))
    r = tot[IX['sd']] / tot[IX['nd']]
    add('mean_dbh_in', r, unitv(sd=1, nd=-r), 1 / tot[IX['nd']])
    add('large_trees', max(tot[IX['large']], 0), unitv(large=1))
    r = max(tot[IX['poor']], 0) / tot[IX['live']]
    add('poor_condition_pct', 100 * r, unitv(poor=1, live=-r), 100 / tot[IX['live']], cap=100.0)
    add('planetree_live', max(tot[IX['plane']], 0), unitv(plane=1))
    jm = bor.index('Manhattan')
    add('manhattan_live', est[jm, IX['live']], unitv(live=1), jset=[jm])
    r = max(tot[IX['oak']], 0) / tot[IX['live']]
    add('oak_pct', 100 * r, unitv(oak=1, live=-r), 100 / tot[IX['live']], cap=100.0)
    return res


def fallback(f, s, t):
    """Plain weighted estimate, used only if the full procedure stops with an error."""
    t = t.drop_duplicates('tree_id')
    a = t.status == 'Alive'
    d = t.dbh_in
    ok = a & d.between(1, 60)
    w = f.groupby('borough').size() / s[s.disposition == 'completed'].groupby('borough').size()
    b = t.block_id.map(f.drop_duplicates('block_id').set_index('block_id').borough)
    w = b.map(w).fillna(0.0)
    r = a & (t.condition != '')
    big = d.between(18, 60)
    k = np.where(big, 1.0, (a & ~big).sum() / max((r & ~big).sum(), 1))
    v = [w[a].sum(), w[~a].sum(), (w * d)[ok].sum() / w[ok].sum(), w[ok & (d >= 24)].sum(),
         100 * (w * k)[r & (t.condition == 'Poor')].sum() / (w * k)[r].sum(),
         w[a & (t.species == 'Platanus x acerifolia')].sum(), w[a & (b == 'Manhattan')].sum(),
         100 * w[a & t.species.str.startswith('Quercus')].sum() / w[a].sum()]
    return {q: (float(x), .8 * float(x), 1.2 * float(x)) for q, x in zip(QUANTITIES, v)}


def main():
    season, out = sys.argv[1], sys.argv[2]
    log = []
    data = read_season(season)
    try:
        res = estimate(*data, log=log)
        if not all(np.isfinite(res[q][:3]).all() for q in QUANTITIES):
            raise ValueError('non-finite result')
    except Exception as err:
        log.append(f'FULL PROCEDURE FAILED ({err!r}); plain weighted estimate written instead')
        res = fallback(*data)
    with open(out, 'w', encoding='utf-8', newline='') as fh:
        fh.write('quantity,estimate,ci_low,ci_high\n')
        for q in QUANTITIES:
            fh.write(q + ',' + ','.join(f'{v:.6f}' for v in res[q][:3]) + '\n')
    for line in log:
        print(line, file=sys.stderr)


if __name__ == '__main__':
    main()
