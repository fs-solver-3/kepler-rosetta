#!/usr/bin/env python3
"""Estimate eight street-tree quantities from one season's files (see METHODS.md).

usage: python3 estimate.py <season directory> <output csv>
"""
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

QUANT = ['live_trees', 'dead_and_stumps', 'mean_dbh_in', 'large_trees',
         'poor_condition_pct', 'planetree_live', 'manhattan_live', 'oak_pct']
Y = ['N', 'live', 'dead', 'dbhsum', 'elig', 'large', 'poor', 'plane', 'oak']
LOG = {}
OPT = dict(gam=1, jack=1)
JACK = 12
PEN_BASE = 20.0
STIFF = {'N': 5.0, 'live': 5.0, 'elig': 5.0}   # expected count already carries the curve
INFLATE = 1.07          # calibrated on simulated seasons, see METHODS.md


# ---------------------------------------------------------------- reading
def read(folder):
    p = lambda n: os.path.join(folder, n)
    f = pd.read_csv(p('frame_blocks.csv'), dtype={'nta': str, 'borough': str})
    f['trees_2005'] = pd.to_numeric(f.trees_2005, errors='coerce').fillna(0).clip(lower=0)
    f = f.drop_duplicates('block_id').reset_index(drop=True)
    s = pd.read_csv(p('sample_blocks.csv'), dtype=str)
    s['block_id'] = pd.to_numeric(s.block_id)
    s = s.drop_duplicates('block_id')
    s = s[['block_id', 'disposition']].merge(f, on='block_id')   # frame gives nta, borough
    s['done'] = s.disposition.str.strip().str.lower().eq('completed')
    t = pd.read_csv(p('trees.csv'), dtype=str, keep_default_na=False)
    t['block_id'] = pd.to_numeric(t.block_id)
    t['dbh_in'] = pd.to_numeric(t.dbh_in, errors='coerce').fillna(0.0)
    for c in ('tree_id', 'status', 'species', 'condition'):
        t[c] = t[c].str.strip()
    t['tree_id'] = t.tree_id.str.zfill(7)
    return f, s.sort_values('block_id').reset_index(drop=True), t


# ---------------------------------------------------------------- records
def clean_trees(s, t):
    """Drop second uploads, attach neighbourhoods, put diameters in inches."""
    n0 = len(t)
    dup = t.duplicated(['block_id', 'tree_id'])
    LOG['duplicate_records'] = int(dup.sum())
    LOG['duplicate_sessions'] = int(t[dup].block_id.nunique())
    t = t[~dup].merge(s[['block_id', 'nta', 'borough', 'done']], on='block_id')
    t = t[t.done].copy()
    LOG['records_read'], LOG['records_used'] = n0, len(t)
    t['alive'] = t.status.eq('Alive')
    t['rated'] = t.alive & t.condition.isin(['Good', 'Fair', 'Poor'])

    # rating rate of small trees, from neighbourhoods as they stand (robust: median)
    def small_rate(d):
        x = d[d.alive & (d.dbh_in < 18)]
        return x.rated.mean() if len(x) else np.nan
    rate = np.nanmedian([small_rate(d) for _, d in t.groupby('nta')])
    rate = min(max(rate if np.isfinite(rate) else .2, .08), .3)
    # log-diameter distribution of the season (median neighbourhood) as weak evidence
    med = t[t.alive & t.dbh_in.between(1, 200)].groupby('nta').dbh_in.apply(
        lambda v: np.log(v).mean())
    centre = med.median()
    codes = {'inches': 1.0, 'centimetres': 2.54, 'circumference': np.pi}
    unit, t['d'] = {}, t.dbh_in.astype(float)
    eps = .003
    for a, d in t.groupby('nta'):
        x = d[d.alive & (d.dbh_in > 0)]
        ll = {}
        for u, c in codes.items():
            v = np.rint(x.dbh_in / c)
            big = v.between(18, 60).values
            # entries next to the limit may round either way
            sure = (np.abs(x.dbh_in / c - 17.5) > .3).values
            p = np.where(big, 1 - eps, rate)
            r = x.rated.values
            l = np.log(np.where(r, p, 1 - p))[sure].sum()
            # an integer diameter converted and rounded reaches only some integers
            hit = np.abs(np.rint(v * c) - x.dbh_in.values) < .5
            frac = {1.0: 1., 2.54: 1 / 2.54, np.pi: 1 / np.pi}[c]
            l += np.where(hit, np.log(.8 / frac + .2) if c > 1 else 0, np.log(.2)).sum()
            if len(x):
                mu = np.log((x.dbh_in / c).clip(lower=.5)).mean()
                l += -.5 * ((mu - centre) / .35) ** 2
            ll[u] = l
        best = max(ll, key=ll.get)
        unit[a] = best
        if best != 'inches':
            c = codes[best]
            v = np.rint(d.dbh_in / c)
            t.loc[d.index, 'd'] = np.where(d.dbh_in > 0, np.maximum(v, 1), 0)
    LOG['units'] = {a: u for a, u in unit.items() if u != 'inches'}
    t['ok'] = t.alive & t.d.between(1, 60)
    LOG['diameter_errors'] = int((t.alive & ~t.ok).sum())

    # rating weights: trees 18-60 in are all rated, the others are a systematic sample
    t['must'] = t.alive & t.d.between(18, 60)
    o = t[t.alive & ~t.must].sort_values(['block_id', 'tree_id'])
    pos = np.flatnonzero(o.rated.values)
    LOG['rating_step'] = int(pd.Series(np.diff(pos)).mode().iloc[0]) if len(pos) > 1 else None
    LOG['rating_step_share'] = float((np.diff(pos) == LOG['rating_step']).mean()) if len(pos) > 1 else None
    k = len(o) / max(o.rated.sum(), 1)
    LOG['rating_weight'] = float(k)
    m = t.must
    LOG['must_rated_share'] = float(t.rated[m].mean()) if m.any() else None
    km = m.sum() / max((m & t.rated).sum(), 1)
    t['wr'] = np.where(m, km, k)
    sp = t.species.str.lower()
    A = t.alive.astype(float)
    t['N'] = 1.0
    t['live'] = A
    t['dead'] = 1 - A
    t['dbhsum'] = np.where(t.ok, t.d, 0)
    t['elig'] = t.ok.astype(float)
    t['large'] = (t.ok & (t.d >= 24)).astype(float)
    t['poor'] = np.where(t.rated & t.condition.eq('Poor'), t.wr, 0.0)
    t['plane'] = A * sp.str.contains(r'^platanus\s+(?:x|×)\s*acerifolia').values
    t['oak'] = A * sp.str.startswith('quercus').values
    return t


# ---------------------------------------------------------------- stage 1
def pps(size, n):
    """certainty flags and step for sizes listed in nta order"""
    cert = np.zeros(len(size), bool)
    while cert.sum() < n:
        k = n - cert.sum()
        q = ~cert & (size >= size[~cert].sum() / k)
        if not q.any():
            break
        cert |= q
    k = n - cert.sum()
    step = size[~cert].sum() / k if k else np.inf
    return cert, step


def stage1(f, sampled):
    """Decide which size the script used; return inclusion probabilities."""
    g = f.groupby(['borough', 'nta']).trees_2005.agg(M='size', X='sum').reset_index()
    g['s'] = g.nta.isin(sampled)
    out, score, nfeas = {}, {}, {}
    for c in ('X', 'M'):
        parts, sc, nf = [], 0.0, 0
        for b, d in g.sort_values('nta').groupby('borough'):
            z, S = d[c].values.astype(float), d.s.values
            n = int(S.sum())
            cert, step = pps(z, n)
            pi = np.where(cert, 1.0, np.minimum(z / step, 1.0))
            r = ~cert
            hi = np.cumsum(z[r])
            lo = np.r_[0, hi[:-1]]
            sel = S[r]
            width = -1.0
            if sel.sum() == n - cert.sum() and S[cert].all():
                i = np.arange(sel.sum())
                width = 1.0 if not len(i) else ((hi[sel] - i * step).min() - (lo[sel] - i * step).max()) / step
            if width > -1e-9:
                nf += 1
                sc += np.log(max(width, 1e-6))
            else:
                sc -= 30.0
            parts.append(d.assign(pi=pi, cert=cert))
        out[c], score[c], nfeas[c] = pd.concat(parts), sc, nf
    use = 'M' if score['M'] > score['X'] else 'X'
    LOG['stage1_size'] = {'X': 'trees_2005', 'M': 'number of block faces'}[use]
    LOG['stage1_boroughs_reproduced'] = {'trees_2005': nfeas['X'], 'block_count': nfeas['M']}
    r = out[use]
    r['pi'] = r.pi.clip(lower=1e-3)
    return r.set_index('nta')


# ---------------------------------------------------------------- sessions
def sessions(s, t):
    """For every block without inventory: distribution of the number of running
    numbers its session used; 0 = no session was opened (block passed over)."""
    num = pd.to_numeric(t.tree_id.str[-4:], errors='coerce').fillna(0).astype(int)
    b = num.groupby(t.block_id).agg(['min', 'max'])
    s['first'], s['last'] = s.block_id.map(b['min']), s.block_id.map(b['max'])
    s['Nobs'] = s.block_id.map(t.groupby('block_id').size()).fillna(0.0)
    runs = []
    for a, d in s.groupby('nta', sort=False):
        last, pend = 0, []
        for i, done, fi, la in zip(d.index, d.done, d['first'], d['last']):
            if not done:
                pend.append(i)
            elif fi == fi:
                if pend:
                    runs.append((a, pend, max(int(fi) - last - 1, 0)))
                pend, last = [], int(la)
        if pend:
            runs.append((a, pend, None))
    return runs


def surv_table(s, h):
    """P(records >= c | x) for each non-completed block, from completed blocks."""
    c = s[s.done]
    lx = np.log1p(c.trees_2005.values)
    N = c.Nobs.values
    w = c.cw.values
    bo, na = c.borough.values, c.nta.values
    out = {}
    for i, r in s[~s.done].iterrows():
        k = w * np.exp(-.5 * ((lx - np.log1p(r.trees_2005)) / .35) ** 2) + 1e-9 * w
        k = k * np.where(na == r.nta, 15., np.where(bo == r.borough, 1., .02))
        out[i] = (N, k)
    return out


def resolve(s, runs, iters=6):
    """EM for the freeze rate per record (by neighbourhood) and the passed-over
    rates; returns posterior P(lost) and E(records | lost) per block."""
    ntas = list(s.nta.unique())
    miss = s[~s.done]
    h = pd.Series(0.01, index=ntas)
    med = s.groupby('nta').trees_2005.transform('median')
    hi = (s.trees_2005 > med).astype(int)
    # neighbourhoods with a run of missing blocks too short in running numbers
    hard = {a for a, blocks, G in runs if G is not None and G < len(blocks)}
    rho = {(a, j): .3 if a in hard else .01 for a in ntas for j in (0, 1)}
    expo0 = s.groupby('nta').Nobs.sum()
    plost = pd.Series(1.0, index=miss.index)
    EN = pd.Series(0.0, index=miss.index)
    na = s.nta
    natt = s.groupby(['nta', hi]).size()
    for it in range(iters):
        s['cw'] = (1 - s.nta.map(h)) ** (-s.Nobs.clip(upper=60))
        don = surv_table(s, h)
        used = dict.fromkeys(ntas, 0.0)
        for a, blocks, G in runs:
            ha = max(h[a], 1e-4)
            K = 150 if G is None else G
            P = []
            for i in blocks:
                N, w = don[i]
                S = np.bincount(np.minimum(N, K).astype(int), w, K + 1)
                S = S[::-1].cumsum()[::-1] / w.sum()
                c = np.arange(K + 1)
                r = rho[a, hi[i]]
                p = (1 - r) * ha * (1 - ha) ** (c - 1.) * S
                p[0] = r
                P.append(p + (c > 0) * 1e-14)
            if G is None:
                post = [p / p.sum() for p in P]
            else:                                   # condition on the sum
                F = [np.eye(1, K + 1)[0]]
                for p in P:
                    F.append(np.convolve(F[-1], p)[:K + 1])
                B = [np.eye(1, K + 1)[0]]
                for p in P[::-1]:
                    B.append(np.convolve(B[-1], p)[:K + 1])
                B = B[::-1]
                post = []
                for j, p in enumerate(P):
                    rest = np.convolve(F[j], B[j + 1])[:K + 1]
                    q = p * rest[::-1]
                    q = q if q.sum() > 0 else np.eye(1, K + 1)[0]
                    post.append(q / q.sum())
            for i, q in zip(blocks, post):
                pl = 1 - q[0]
                plost[i] = pl
                used[a] += (q * np.arange(K + 1)).sum()
                N, w = don[i]
                if pl > 1e-9:
                    # E[N | N>=c] averaged over the posterior of c
                    Ni = np.minimum(N, K).astype(int)
                    w0 = np.bincount(Ni, w, K + 1)[::-1].cumsum()[::-1]
                    w1 = np.bincount(Ni, w * N, K + 1)[::-1].cumsum()[::-1]
                    c = np.arange(K + 1)
                    e = np.where(w0 > 0, w1 / np.where(w0 > 0, w0, 1), c * 1.15)
                    EN[i] = (q[1:] * np.maximum(e, c)[1:]).sum() / pl
        # freeze rate with gamma shrinkage between neighbourhoods
        L = plost.groupby(na[plost.index]).sum().reindex(ntas).fillna(0)
        E = expo0.reindex(ntas) + pd.Series(used)
        E = E.clip(lower=1)
        hb = L.sum() / E.sum()
        if hb > 0:
            v = (((L - hb * E) ** 2).sum() - (hb * E).sum()) / (E ** 2).sum()
            v = max(v, (.1 * hb) ** 2)
            al = hb ** 2 / v
            h = ((L + al) / (E + al / hb)).clip(upper=.3)
        else:
            h[:] = 0.0
        # passed-over rates
        for a in ntas:
            for j in (0, 1):
                ix = [i for i in miss.index[na[miss.index] == a] if hi[i] == j]
                tot = natt.get((a, j), 0)
                rho[a, j] = ((1 - plost[ix]).sum() + .002) / (tot + 1.)
    s['cw'] = (1 - s.nta.map(h)) ** (-s.Nobs.clip(upper=60))
    s['plost'] = plost.reindex(s.index).fillna(0.0)
    s['EN'] = EN.reindex(s.index).fillna(0.0)
    LOG['lost_sessions'] = float(plost.sum())
    LOG['passed_over'] = float((1 - plost).sum())
    LOG['freeze_rate_per_record'] = float(hb)
    pa = (1 - plost).groupby(na[plost.index]).sum()
    LOG['passed_over_by_nta'] = {a: round(v, 1) for a, v in pa.items() if v > .5}
    LOG['lost_by_nta_range'] = [float(L.min()), float(L.max())]
    return s


# ---------------------------------------------------------------- estimation
def basis(x):
    x = np.asarray(x, float)
    return np.c_[np.ones(len(x)), np.minimum(x, 3), np.clip(x - 3, 0, 17),
                 np.clip(x - 20, 0, 40)]


def expected_records(f, s, g):
    """expected number of records of every block given borough and 2005 count"""
    f['m'] = 0.0
    n = s.groupby('nta').block_id.transform('size')
    dw = s.nta.map(g.M) / n / s.nta.map(g.pi)
    y = np.where(s.done, s.Nobs, s.EN)
    w = np.where(s.done, 1.0, s.plost) * dw
    s['m'] = 0.0
    allb = basis(s.trees_2005)
    v = 3 + .5 * np.minimum(s.trees_2005, 60).values
    wt = (w / v).values if hasattr(w, 'values') else w / v
    pooled = np.linalg.lstsq(allb * np.sqrt(wt)[:, None], y * np.sqrt(wt), rcond=None)[0]
    for b in f.borough.unique():
        k = (s.borough == b).values
        A, q = allb[k], wt[k] / wt[k].mean()
        R = np.diag([0.0, 3., 30., 300.])            # light pull to the pooled curve
        co = np.linalg.solve(A.T @ (A * q[:, None]) + R, A.T @ (y[k] * q) + R @ pooled)
        kf = (f.borough == b).values
        f.loc[kf, 'm'] = np.maximum(basis(f.trees_2005[kf]) @ co, 1.0)
        s.loc[k, 'm'] = np.maximum(A @ co, 1.0)


def curve_features(x, borough, names):
    x = np.minimum(np.asarray(x, float), 40)
    L = np.log1p(np.asarray(x, float))
    z = np.asarray(x) == 0
    c = [z, L, np.clip(L - 1.5, 0, None), np.clip(L - 2.7, 0, None)]
    for b in names:
        k = np.asarray(borough) == b
        c += [k * z, k * L]
    return np.column_stack(c).astype(float)


def within_curve(F, y, w, code, pen, off, b0=None):
    """Relative curve off * exp(F b) of y over the 2005 count: Poisson likelihood with one
    free level per neighbourhood, so only comparisons inside neighbourhoods count."""
    n = code.max() + 1
    b = np.zeros(F.shape[1]) if b0 is None else b0.copy()
    ysum = np.bincount(code, w * y, n)

    def fit(b):
        mu = off * np.exp(np.clip(F @ b, -8, 8))
        lev = ysum / np.bincount(code, w * mu, n)
        return mu * lev[code]
    phi = 1.0
    for it in range(25):
        mu = fit(b)
        if it % 5 == 0:
            phi = max((w * (y - mu) ** 2).sum() / max((w * mu).sum(), 1e-9), 1.0)
        wm = w * mu
        s = np.maximum(np.bincount(code, wm, n), 1e-12)
        mean = np.column_stack([np.bincount(code, wm * F[:, k], n) / s for k in range(F.shape[1])])
        Z = F - mean[code]
        H = Z.T @ (Z * wm[:, None]) + phi * np.diag(pen)
        st = np.linalg.solve(H, Z.T @ (w * (y - mu)) - phi * pen * b)
        st *= min(1, 1 / max(np.abs(st).max(), 1e-9))
        b = b + st
        if np.abs(st).max() < (1e-6 if b0 is None else 1e-3):
            break
    return b


def nta_totals(f, s, t, g):
    """neighbourhood totals of the Y variables and block residuals"""
    yb = t.groupby('block_id')[Y].sum()
    done = s[s.done].copy()
    done[Y] = yb.reindex(done.block_id).fillna(0.0).values
    names = sorted(f.borough.unique())
    pen = PEN_BASE * np.array([1., 1., 4., 4.] + [25.] * (2 * len(names)))
    Fd = curve_features(done.trees_2005, done.borough, names)
    Fs = curve_features(s.trees_2005, s.borough, names)
    Ff = curve_features(f.trees_2005, f.borough, names)
    code = pd.factorize(done.nta)[0]
    yall, cwall, offd = done[Y].values, done.cw.values, done.m.values
    B = np.column_stack([within_curve(Fd, yall[:, k], cwall, code, pen * STIFF.get(Y[k], 1.), offd) for k in range(len(Y))])
    ex = lambda F, d, B: np.exp(np.clip(F @ B, -8, 8)) * d.m.values[:, None]
    Md, Ms, Mf = ex(Fd, done, B), ex(Fs, s, B), ex(Ff, f, B)
    Lf = np.log1p(f.trees_2005.values)
    fi, di, si = (d.groupby('nta').indices for d in (f, done, s))
    Um = f.groupby('nta').m.sum()
    T, res, keep = {}, {}, {}
    num, den = np.zeros((len(Y), len(Y))), np.zeros((len(Y), len(Y)))
    for a, k in di.items():
        yy, cw, mu = done[Y].values[k], done.cw.values[k], Md[k]
        U = Mf[fi[a]].sum(0)
        r = (cw[:, None] * yy).sum(0) / (cw[:, None] * mu).sum(0)
        # number of records: lost sessions enter with their expected records
        q = s.iloc[si[a]]
        W = np.where(q.done, 1.0, q.plost)
        rn = (W * np.where(q.done, q.Nobs, q.EN)).sum() / (W * Ms[si[a], 0]).sum()
        T[a] = r * U * (rn / r[0] if r[0] > 0 else 1.0)
        # residuals: sampling error of the level plus the blocks not observed
        r = T[a] / U
        u = yy - mu * r
        n = len(k)
        un = np.maximum(U - mu.sum(0), 0)
        c = cw / cw.sum() * n
        k2 = (un / (c[:, None] * mu).sum(0)) ** 2 * c[:, None] ** 2 + un / mu.sum(0)
        res[a] = u * np.sqrt(k2 * n / max(n - 1, 1))
        # neighbourhood deviations from the common curve (slope on log count)
        L = np.log1p(done.trees_2005.values[k])
        Lb = (c[:, None] * mu * L[:, None]).sum(0) / (c[:, None] * mu).sum(0)
        uz = u * (L[:, None] - Lb)
        DD = r * (mu * (L[:, None] - Lb) ** 2).sum(0)
        A = uz.sum(0)
        num += np.outer(A, A) - uz.T @ uz * n / max(n - 1, 1)
        den += np.outer(DD, DD)
        keep[a] = r * (Mf[fi[a]] * (Lf[fi[a]][:, None] - Lb)).sum(0)
    # delete-a-group replicates of the common curves
    TB = []
    grp = np.random.default_rng(1).permutation(code.max() + 1) % JACK
    order = pd.factorize(done.nta)[1]
    sc_ = order.get_indexer(s.nta)
    fc_ = order.get_indexer(f.nta)
    nn = len(order)
    inf = fc_ >= 0
    W = np.where(s.done, 1.0, s.plost)
    recs = np.bincount(sc_, W * np.where(s.done, s.Nobs, s.EN), nn)
    agg = lambda c, v: np.column_stack([np.bincount(c, v[:, k], nn) for k in range(v.shape[1])])
    ysum = agg(code, cwall[:, None] * yall)
    for j in range(JACK if OPT['jack'] else 0):
        k = grp[code] != j
        cj = pd.factorize(code[k])[0]
        Bj = np.column_stack([within_curve(Fd[k], yall[k, i], cwall[k], cj, pen * STIFF.get(Y[i], 1.), offd[k], B[:, i])
                              for i in range(len(Y))])
        r = ysum / agg(code, cwall[:, None] * ex(Fd, done, Bj))
        rn = recs / np.bincount(sc_, W * ex(Fs, s, Bj)[:, 0], nn)
        Uj = agg(fc_[inf], ex(Ff[inf], f[inf], Bj))
        TB.append(pd.DataFrame(r * Uj * (rn / r[:, 0])[:, None], index=order, columns=Y))
    ev, vec = np.linalg.eigh(num / np.maximum(den, 1e-9))
    root = vec * np.sqrt(np.maximum(ev, 0))                # slope covariance = root root'
    for a in res:
        res[a] = np.vstack([res[a], root.T * keep[a]])     # V2 of a combination = sum of squares
    return pd.DataFrame(T, index=Y).T, res, Um, TB


def combine(f, s, t, g):
    T, res, Um, TB = nta_totals(f, s, t, g)
    g['P'] = Um.reindex(g.index)
    g['z'] = 0.0
    # context effect of the neighbourhood's 2005 density: one slope per variable,
    # pooled over boroughs, on z = X - (borough ratio X/P) * P
    zrest = {}
    num, den = np.zeros(len(Y)), 0.0
    for b, d in g.groupby('borough'):
        r = d[d.index.isin(T.index) & ~d.cert]
        if len(r) < 2:
            zrest[b] = 0.0
            continue
        w = 1 / r.pi.values
        sp = (w * r.P.values).sum()
        q = (w * r.X.values).sum() / sp
        z = r.X.values - q * r.P.values
        e = T.loc[r.index].values - np.outer(r.P.values, (w[:, None] * T.loc[r.index].values).sum(0) / sp)
        ww = w * (w - 1) + 1e-9
        num += (ww[:, None] * z[:, None] * e).sum(0)
        den += (ww * z ** 2).sum()
        g.loc[r.index, 'z'] = z
        o = d[~d.cert]
        zrest[b] = o.X.sum() - q * o.P.sum()
    gam = (num / den if den > 0 else num) * OPT['gam']
    tot, parts, rep = {}, {}, {}
    for b, d in g.groupby('borough'):
        S = d[d.index.isin(T.index)]
        c = S[S.cert]
        r = S[~S.cert]
        Tc = T.loc[c.index].sum().values
        rest = d.P.sum() - c.P.sum()                       # all non-certainty neighbourhoods
        if len(r):
            w = 1 / r.pi.values
            B = (w[:, None] * T.loc[r.index].values).sum(0) / (w * r.P.values).sum()
            Tr = B * rest + gam * zrest[b]
        else:
            Tr, B = np.zeros(len(Y)), np.zeros(len(Y))
        tot[b] = Tc + Tr
        parts[b] = (c, r, B, rest)
        # effect of replicated curves on the borough total
        rep[b] = []
        for Tj in TB:
            dT = Tj.loc[S.index].values - T.loc[S.index].values
            wt = np.where(S.cert, 1.0, 1 / S.pi.values)
            if len(r):
                wt = np.where(S.cert, 1.0, wt * rest / (r.P.values / r.pi.values).sum())
            rep[b].append((wt[:, None] * dT).sum(0))
    G = sum(tot.values())
    ix = {y: i for i, y in enumerate(Y)}

    def var(lin, only=None):
        """variance and Satterthwaite df of total of Y @ lin"""
        v, dd = 0.0, 0.0
        for b, (c, r, B, rest) in parts.items():
            if only and b != only:
                continue
            for a in c.index:
                x = ((res[a] @ lin) ** 2).sum()
                v += x
                dd += x ** 2 / 40
            n = len(r)
            if n:
                pi = r.pi.values
                k = rest / (r.P.values / pi).sum()         # ratio adjustment
                e = (T.loc[r.index].values @ lin - B @ lin * r.P.values - gam @ lin * r.z.values) / pi * k
                q = 1 - pi
                eb = (q * e).sum() / max(q.sum(), 1e-9)
                v1 = n / max(n - 1, 1) * (q * (e - eb) ** 2).sum()
                v2 = sum(((res[a] @ lin) ** 2).sum() for a in r.index) * k ** 2
                v += v1 + v2
                dd += (v1 + v2) ** 2 / max(n - 1, 1)
        if TB:
            dj = sum(np.array(rep[b]) for b in rep if not only or b == only) @ lin
            cap = 4 * np.median(np.abs(dj))                # one group must not rule the variance
            dj = np.clip(dj, -cap, cap)
            vj = (JACK - 1) / JACK * (dj ** 2).sum()
            v += vj
            dd += vj ** 2 / (JACK - 1)
        return v, (v ** 2 / dd if dd > 0 else 50)

    out = {}

    def put(name, est, lin, only=None, scale=1.0):
        v, df = var(lin, only)
        hw = stats.t.ppf(.975, max(df, 3)) * np.sqrt(v) * INFLATE * scale
        out[name] = (est * scale, max(est * scale - hw, 0.0), est * scale + hw)

    def unit(y):
        e = np.zeros(len(Y))
        e[ix[y]] = 1
        return e
    for q, y in (('live_trees', 'live'), ('dead_and_stumps', 'dead'),
                 ('large_trees', 'large'), ('planetree_live', 'plane')):
        put(q, G[ix[y]], unit(y))
    put('manhattan_live', tot['Manhattan'][ix['live']], unit('live'), 'Manhattan')
    for q, a, b, k in (('mean_dbh_in', 'dbhsum', 'elig', 1.), ('poor_condition_pct', 'poor', 'live', 100.),
                       ('oak_pct', 'oak', 'live', 100.)):
        R = G[ix[a]] / G[ix[b]]
        put(q, R, (unit(a) - R * unit(b)) / G[ix[b]], None, k)
    return out


def selection_check(f, s):
    """x-distribution of assigned blocks against the frame, by neighbourhood"""
    low = {}
    for a, d in s.groupby('nta'):
        x = f.trees_2005[f.nta == a].rank().values
        N, n = len(x), len(d)
        if n >= N:
            continue
        rk = pd.Series(x, index=f.block_id[f.nta == a])[d.block_id].mean()
        sd = np.sqrt(x.var(ddof=1) / n * (1 - n / N))
        z = (rk - x.mean()) / max(sd, 1e-9)
        low[a] = z
    z = pd.Series(low)
    LOG['stage2_z_mean_sd'] = [float(z.mean()), float(z.std())]
    LOG['stage2_favoured_small'] = {a: round(v, 1) for a, v in z[z < -3].items()}


def run(folder):
    f, s, t = read(folder)
    t = clean_trees(s, t)
    g = stage1(f, set(s.nta))
    selection_check(f, s)
    s = resolve(s, sessions(s, t))
    expected_records(f, s, g)
    return combine(f, s, t, g)


def main():
    out = run(sys.argv[1])
    lines = ['quantity,estimate,ci_low,ci_high']
    for q in QUANT:
        e, l, h = out[q]
        lines.append('%s,%.6f,%.6f,%.6f' % (q, e, min(l, e), max(h, e)))
    with open(sys.argv[2], 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(lines) + '\n')
    for k, v in LOG.items():
        print(k, ':', v)


if __name__ == '__main__':
    main()
