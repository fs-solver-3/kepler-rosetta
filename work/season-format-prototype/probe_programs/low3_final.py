#!/usr/bin/env python3
"""Street-tree sample inventory -> eight population estimates with 95% CIs.

usage: estimate.py SEASON_DIR OUT_CSV        (see METHODS.md)
Diagnostics about the departures found are written to stderr.
"""
import itertools
import math
import os
import sys

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ.setdefault(_v, "1")      # small matrices: threads only cost time

import numpy as np
import pandas as pd

QUANT = ['live_trees', 'dead_and_stumps', 'mean_dbh_in', 'large_trees',
         'poor_condition_pct', 'planetree_live', 'manhattan_live', 'oak_pct']
N_NTA = {'Manhattan': 16, 'Bronx': 20, 'Brooklyn': 28, 'Queens': 32,
         'Staten Island': 12}
UNITS = {'inches': 1.0, 'circumference': math.pi, 'centimetres': 2.54}
XBINS = [-1, 0, 1, 2, 3, 4, 6, 8, 10, 13, 17, 25, 40, 1e9]
Z95 = 1.96
# widening for variance terms not modelled, set by simulation (see METHODS.md)
SE_INFLATE = {'live_trees': 1.10, 'manhattan_live': 1.14}
SE_INFLATE_OTHER = 1.22


# ------------------------------------------------------------- diagnostics --
def stage1_check(F, sel, log):
    """Is each borough's selection reproducible with size = 2005 trees or
    size = number of block faces (certainty rule + one random start)?"""
    out = {}
    for size in ('X', 'N'):
        ok = {}
        for b, n in N_NTA.items():
            g = F[F.borough == b].sort_values('nta').set_index('nta')
            r = g[size].astype(float)
            s = [u for u in g.index if u in sel]
            cert = []
            while n > len(cert) and len(r):
                z = r[r >= r.sum() / (n - len(cert))]
                if not len(z):
                    break
                cert += list(z.index)
                r = r.drop(z.index)
            k = n - len(cert)
            hit = [u for u in r.index if u in sel]
            good = set(cert) <= set(s) and len(hit) == k
            if good and k > 0:
                step = r.sum() / k
                cu = r.cumsum()
                lo = max(cu[u] - r[u] - j * step for j, u in enumerate(hit))
                hi = min(cu[u] - j * step for j, u in enumerate(hit))
                good = min(hi, step) - max(lo, 0) > -1e-6 * step
            ok[b] = bool(good)
        out[size] = ok
    nx, nn = sum(out['X'].values()), sum(out['N'].values())
    log('stage 1: boroughs consistent with size=trees_2005: %d/5, with '
        'size=number of block faces: %d/5' % (nx, nn))
    return out


def detect_units(t, log):
    """Unit of the diameter entries of each neighbourhood.

    Main evidence: every live tree of true diameter 18-60 is rated, the others
    only at the systematic rate. Secondary: the diameter distribution."""
    A = t[(t.status == 'Alive') & (t.dbh_in > 0)]
    rated = A.condition.notna().values
    e = A.dbh_in.values.astype(float)
    small = e < 18                      # below 18 in under every unit
    rate = np.clip(rated[small].mean() if small.any() else .2, .05, .5)
    conv = {u: np.rint(e / f) for u, f in UNITS.items()}
    ll = {}
    for u, d in conv.items():
        big = (d >= 18) & (d <= 60)
        edge = (d == 17) | (d == 18) | (d == 60) | (d == 61)
        eps = np.where(edge, .05, .002)
        ll[u] = np.where(big, np.where(rated, np.log(1 - eps), np.log(eps)),
                         np.where(rated, math.log(rate), math.log(1 - rate)))
    L = pd.DataFrame(ll)
    L['nta'] = A.nta.values
    S = L.groupby('nta').sum()
    S['inches'] += 4.0                  # prior favours the protocol
    first = S.idxmax(axis=1)
    ref = conv['inches'][(A.nta.map(first) == 'inches').values]
    if len(ref) > 500:                  # weak help from the distribution
        h = np.bincount(np.clip(ref, 0, 80).astype(int), minlength=81) + 1.0
        h = np.convolve(np.pad(h, 3, mode='edge'), np.ones(7) / 7, 'valid')
        h /= h.sum()
        for u, f in UNITS.items():
            q = np.log(h[np.clip(conv[u], 0, 80).astype(int)] / f)
            S[u] += .1 * pd.Series(q).groupby(A.nta.values).sum()
    unit = S.idxmax(axis=1)
    for u in ('circumference', 'centimetres'):
        k = sorted(unit.index[unit == u])
        log('units: %d neighbourhoods in %s %s' % (len(k), u, k))
    return unit


# ------------------------------------------------- not_completed block faces --
def sessions(s, log):
    """Running-number gaps next to runs of not_completed block faces.
    Returns list of (nta, positions, gap); gap None = after last session."""
    segs = []
    for n, g in s.groupby('nta', sort=False):
        last, pend = 0, []
        for i, r0, r1 in zip(g.index, g.rmin.values, g.rmax.values):
            if np.isnan(r0):
                pend.append(i)
                continue
            if pend:
                segs.append((n, pend, int(max(r0 - last - 1, 0))))
            pend, last = [], r1
        if pend:
            segs.append((n, pend, None))
    return segs


def features(f):
    f = f.sort_values('block_id').reset_index(drop=True)
    g = f.groupby('nta').trees_2005
    x = f.trees_2005.values.astype(float)
    z0 = (x == 0).astype(float)
    cols = []
    lab = np.digitize(x, XBINS[1:-1], right=True)
    B = np.zeros((len(f), len(XBINS) - 1))
    B[np.arange(len(f)), lab] = 1
    cols.append(B)
    bor = sorted(f.borough.unique())
    cols.append(np.column_stack([(f.borough == b).astype(float)
                                 for b in bor[1:]]))
    for w in (5, 15):                   # 2005 counts of nearby block numbers
        r = g.rolling(2 * w + 1, center=True, min_periods=1)
        su = r.sum().reset_index(level=0, drop=True).reindex(f.index).values
        c = r.count().reset_index(level=0, drop=True).reindex(f.index).values
        v = np.log1p(np.maximum(su - x, 0) / np.maximum(c - 1, 1))
        v = v - v.mean()
        cols += [v[:, None], (v * z0)[:, None]]
    v = np.log1p(g.transform('mean').values)
    cols.append((v - v.mean())[:, None])
    return f, np.column_stack(cols)


def glm(Z, y, w, ZF, ridge=1.0):
    """Quasi-Poisson log-linear regression; predictions for the rows of ZF."""
    y = np.maximum(y, 0)
    m0 = max((w @ y) / w.sum(), 1e-9)
    nb = len(XBINS) - 1
    pen = np.full(Z.shape[1], ridge * m0)   # weak shrinkage to a flat rate
    b = np.zeros(Z.shape[1])
    off = math.log(m0)
    for _ in range(40):
        eta = np.clip(off + Z @ b, off - 6, off + 5)
        mu = np.exp(eta)
        H = (Z * (w * mu)[:, None]).T @ Z + np.diag(pen)
        d = np.linalg.solve(H, Z.T @ (w * (y - mu)) - pen * b)
        d *= min(1, 1.5 / max(np.abs(d).max(), 1e-12))
        b += d
        if np.abs(d).max() < 1e-7:
            break
    return np.exp(np.clip(off + ZF @ b, off - 6, off + 5))


def hazards(L, E):
    """Loss probability per record by neighbourhood: gamma-Poisson empirical
    Bayes, so both a common rate and a few bad handhelds are accommodated."""
    from scipy.special import gammaln
    L, E = np.asarray(L, float), np.asarray(E, float)
    if L.sum() < .5:
        return np.zeros(len(L))
    p = L.sum() / E.sum()
    best = None
    for a in (.05, .1, .2, .4, .8, 1.5, 3, 6, 12, 25, 50, 100, 1000):
        r = a / p
        ll = (gammaln(L + a) - gammaln(a) + a * np.log(r / (r + E))
              + L * np.log(E / (r + E) + 1e-300)).sum()
        if best is None or ll > best[0] + 1e-9:
            best = (ll, a)
    a = best[1]
    return np.minimum((L + a) / (E + a / p), .5)


def impute_lost(s, segs, mu, Y, m, comp, log):
    """Expected block totals of the lost sessions.

    s: assigned blocks (sorted), mu: predicted size, Y: block totals of the
    completed blocks (nan rows otherwise), m: records, comp: bool."""
    n = len(s)
    ntas, code = np.unique(s.nta.values, return_inverse=True)
    x = s.trees_2005.values
    flagged = {c for c, p, G in segs if G == 0}
    npass = sum(len(p) for c, p, G in segs if G == 0)
    log('not_completed: %d; %d without a gap in the running numbers (passed '
        'over) in %d neighbourhoods' % ((~comp).sum(), npass, len(flagged)))
    phi = np.zeros(n)                   # probability of "passed over"
    rank = s.groupby('nta').trees_2005.rank(pct=True).values
    odds = np.zeros(n)
    amb = []
    if flagged:
        fl = s.nta.isin(flagged).values
        sure = np.zeros(n, bool)
        for c, p, G in segs:
            if G == 0:
                sure[p] = True
        k = fl & (sure | comp)
        X = np.column_stack([np.ones(n), rank - .5, (rank - .5) ** 2])
        b = np.zeros(3)
        for _ in range(50):
            q = 1 / (1 + np.exp(-np.clip(X[k] @ b, -20, 20)))
            H = (X[k] * (q * (1 - q))[:, None]).T @ X[k] + np.diag([.01, .5, .5])
            d = np.linalg.solve(H, X[k].T @ (sure[k] - q) - [.01, .5, .5] * b)
            b += np.clip(d, -3, 3)
        odds[fl] = np.exp(np.clip(X[fl] @ b, -9, 9))
        phi[sure] = 1
    ratio = m[comp] / mu[comp]

    E = np.bincount(code[comp], m[comp], minlength=len(ntas))
    cidx = {c: i for i, c in enumerate(ntas)}
    for c, p, G in segs:
        if G:
            E[cidx[c]] += G
    E = np.maximum(E, 1)
    haz = np.full(len(ntas), .02)
    for it in range(3):
        wr = (1 - haz[code[comp]]) ** (-m[comp])
        o = np.argsort(ratio)
        cs = np.cumsum(wr[o][::-1])[::-1] / wr.sum()
        rs = ratio[o]

        def SF(v):                      # P(size/predicted size >= v)
            i = np.minimum(np.searchsorted(rs, v - 1e-9), len(rs) - 1)
            return np.maximum(cs[i], 1e-6)
        for c, p, G in segs:
            if c not in flagged or G == 0:
                continue
            h = max(haz[cidx[c]], 1e-4)
            p = np.array(p)
            if G is None:
                pl = 1 - np.mean((1 - h) ** np.outer(mu[p], ratio), axis=1)
                phi[p] = odds[p] / (odds[p] + pl)
                continue
            k = len(p)
            if k == 1:
                phi[p] = 0
                continue
            if k > 10:
                phi[p] = odds[p] / (odds[p] + 1 - (1 - h) ** mu[p])
                continue
            tot, acc = 0., np.zeros(k)
            for S in itertools.product((0, 1), repeat=k):
                S = np.array(S, bool)   # True = lost
                l = S.sum()
                if l == 0 or l > G:
                    continue
                w = math.comb(G - 1, l - 1) * h ** l * (1 - h) ** (G - l)
                w *= np.prod(SF(G / l / mu[p[S]])) * np.prod(odds[p[~S]])
                tot += w
                acc += w * ~S
            phi[p] = acc / tot if tot > 0 else 0
        L = np.bincount(code[~comp], 1 - phi[~comp], minlength=len(ntas))
        haz = hazards(L, E)
    log('lost sessions: %.1f, loss rate per record: overall %.4f, by '
        'neighbourhood %.4f-%.4f' % (L.sum(), L.sum() / E.sum(),
                                     haz.min(), haz.max()))
    # expected totals given "at least g records", by weighted donors
    Yi = Y.copy()
    info = np.where(comp, 1., 0.)
    di = np.flatnonzero(comp)
    a = (1 - haz[code[di]]) ** (-m[di])
    md, lmu, Yd = m[di], np.log(mu[di]), Y[di]
    ncd, bod = code[di], s.borough.values[di]
    for c, p, G in segs:
        p = np.array(p)
        lost = p[phi[p] < .999]
        if G == 0 or not len(lost):
            continue
        l = int(np.clip(round((1 - phi[lost]).sum()), 1, G or 99))
        for j in lost:
            loc = np.where(ncd == code[j], 20., np.where(bod == s.borough.values[j], 3., 1.))
            base = a * loc * np.exp(-.5 * ((lmu - math.log(mu[j])) / .25) ** 2)
            base += 1e-12 * a
            if G is None:
                w = base * (1 - (1 - max(haz[code[j]], 1e-4)) ** md)
            elif l == 1:
                w = base * (md >= G)
                if w.sum() <= 1e-9 * base.sum():
                    w = a * (md >= G) + 1e-9 * a * (md == md.max())
            else:
                gs = np.arange(1, G - l + 2)
                lw = np.array([math.lgamma(G - g) - math.lgamma(G - g - l + 2)
                               for g in gs])
                pg = np.exp(lw - lw.max()) * SF((G - gs) / (l - 1) / mu[lost].mean()) ** (l - 1)
                cum = np.concatenate([[0], np.cumsum(pg)])
                w = base * cum[np.minimum(md, len(gs)).astype(int)]
            w = w / w.sum()
            y = w @ Yd
            if G is not None and l == 1:    # never below what was used
                mm = w @ md
                if mm < G:
                    y = y * G / mm
            Yi[j] = y
            b = base / base.sum()
            v0 = b @ (md - b @ md) ** 2
            v1 = w @ (md - w @ md) ** 2
            info[j] = np.clip(1 - v1 / max(v0, 1e-9), 0, 1)
    wt = np.where(comp, 1., 1 - phi)
    return Yi, wt, info * wt, a


# ------------------------------------------------------------- estimation --
class Pop:
    """Frame-level bookkeeping shared by all totals."""

    def __init__(self, f, s, pos, wt, info):
        self.nta, self.fc = np.unique(f.nta.values, return_inverse=True)
        self.nb = len(self.nta)
        self.sc = self.fc[pos]
        bo = pd.Series(f.borough.values).groupby(self.fc).first()
        self.bor = bo.values
        self.pos, self.wt, self.info = pos, wt, info

    def total(self, y, muF, resid=False, boroughs=None):
        """BLUP of the population total under y = mu*(theta_b+u_nta)+e,
        var(e) = sigma2_b*mu, var(u) = tau2. Returns estimate, variance."""
        mu = muF[self.pos]
        k = self.nb
        def S(v):
            return np.bincount(self.sc, v, minlength=k)
        G = np.bincount(self.fc, muF, minlength=k)
        gw, gi, yw = S(mu * self.wt), S(mu * self.info), S(y * self.wt)
        ok = gi > 0
        t = np.where(ok, yw / np.where(gw > 0, gw, 1), 0)
        # residual variance from completed block faces, reweighted
        r = y - mu * t[self.sc]
        full = self.cw
        bs = self.bor[self.sc]
        sig = np.zeros(k)
        # lost sessions remove big blocks: cw restores their share
        for b in np.unique(self.bor):
            q = bs == b
            nn = ok[self.bor == b].sum()
            c = (full[q] > 0).sum()
            sig[self.bor == b] = ((full[q] * r[q] ** 2).sum() / max((full[q] * mu[q]).sum(), 1e-12)
                                  * c / max(c - nn, 1))
        v = np.where(ok, sig / np.where(ok, gi, 1), np.inf)
        base = 0. if resid else 1.
        th = np.full(k, base)
        # tau2: method of moments pooled over the boroughs
        num = den = 0.
        for b in np.unique(self.bor):
            q = ok & (self.bor == b)
            w = gi[q] / sig[q].clip(1e-12)
            if q.sum() < 3 or w.sum() == 0:
                continue
            tb = (w @ t[q]) / w.sum()
            num += (w @ (t[q] - tb) ** 2) - (q.sum() - 1)
            den += w.sum() - (w @ w) / w.sum()
        tau = max(num / den, 0) if den > 0 else 0.
        est = var = 0.
        for b in np.unique(self.bor):
            if boroughs is not None and b not in boroughs:
                continue
            q = self.bor == b
            o = q & ok
            R = G[q] - gw[q]
            iv = 1 / (tau + v[o] + 1e-12)
            tb = (iv @ t[o]) / iv.sum() if o.any() else base
            sh = np.where(ok[q], tau / (tau + v[q] + 1e-12), 0)
            th = tb + sh * (t[q] - tb)
            est += yw[q].sum() + R @ th
            var += (R ** 2 @ (tau * (1 - sh)) + (R @ (1 - sh)) ** 2 / max(iv.sum(), 1e-12)
                    + (sig[q] * R).sum())
        return est, var


def estimate(f, s, t, log=lambda *_: None):
    t = t.copy()
    f, ZF = features(f)
    posmap = pd.Series(np.arange(len(f)), index=f.block_id.values)
    s = s.drop_duplicates('block_id')
    s = s[s.block_id.isin(posmap.index)].copy()
    s['trees_2005'] = f.trees_2005.values[posmap[s.block_id].values]
    s['nta'] = f.nta.values[posmap[s.block_id].values]
    s['borough'] = f.borough.values[posmap[s.block_id].values]
    s = s.sort_values(['nta', 'block_id']).reset_index(drop=True)

    n0 = len(t)
    dup = t.duplicated(['block_id', 'tree_id'])
    log('duplicate uploads: %d records on %d block faces set aside of %d' %
        (dup.sum(), t.block_id[dup].nunique(), n0))
    t = t[~dup]
    t = t.merge(s[['block_id', 'nta']], on='block_id')
    t['run'] = t.tree_id.str[-4:].astype(int)
    t['dbh_in'] = pd.to_numeric(t.dbh_in, errors='coerce').fillna(0)

    F = f.groupby(['borough', 'nta']).trees_2005.agg(X='sum', N='size').reset_index()
    try:
        stage1_check(F, set(s.nta), log)
    except Exception as ex:             # diagnostic only
        log('stage 1 check failed: %r' % ex)

    unit = detect_units(t, log)
    fac = t.nta.map(unit).map(UNITS).fillna(1.0).values
    d = np.rint(t.dbh_in.values / fac)
    d = np.where((t.dbh_in.values > 0) & (d == 0), 1, d)
    alive = (t.status == 'Alive').values
    valid = alive & (d >= 1) & (d <= 60)
    log('live trees with diameter 0 or >60 in: %d' % (alive & ~valid).sum())
    big = alive & (d >= 18) & (d <= 60)
    rated = alive & t.condition.notna().values
    oth = alive & ~big
    order = np.lexsort((t.tree_id.values, t.block_id.values))
    pat = np.diff(np.flatnonzero(rated[order][oth[order]]))
    log('rating: spacing of rated trees in the list of other trees %s; %d of '
        '%d trees of 18-60 in rated' % (dict(zip(*[v.tolist() for v in np.unique(
            pat, return_counts=True)])), (rated & big).sum(), big.sum()))
    wr = np.zeros(len(t))
    for k in (big, oth):
        r = (k & rated).sum()
        wr[k & rated] = k.sum() / max(r, 1)
    sp = t.species.fillna('').str.strip()
    V = pd.DataFrame({
        'block_id': t.block_id.values, 'm': 1.,
        'live': alive * 1., 'dead': ~alive * 1., 'dsum': np.where(valid, d, 0),
        'dcnt': valid * 1., 'large': (valid & (d >= 24)) * 1.,
        'poor': wr * (t.condition == 'Poor').values,
        'plane': (alive & (sp == 'Platanus x acerifolia').values) * 1.,
        'oak': (alive & sp.str.startswith('Quercus').values) * 1.,
        'run': t.run.values})
    g = V.groupby('block_id')
    T = g[[c for c in V if c not in ('block_id', 'run')]].sum()
    rr = g.run.agg(['min', 'max'])
    names = list(T.columns)
    Y = T.reindex(s.block_id).values
    s['rmin'] = rr['min'].reindex(s.block_id).values
    s['rmax'] = rr['max'].reindex(s.block_id).values
    comp = (s.disposition == 'completed').values & ~np.isnan(Y[:, 0])
    # a completed block face without rows would be an empty one
    empty = (s.disposition == 'completed').values & np.isnan(Y[:, 0])
    s = s[~empty].reset_index(drop=True)
    Y, comp = Y[~empty], comp[~empty]
    m = Y[:, 0].copy()
    pos = posmap[s.block_id].values
    Z = ZF[pos]

    # stage-2 selection against the 2005 counts (diagnostic only)
    low = []
    for n, q in s.groupby('nta'):
        a = f.trees_2005[f.nta == n]
        if len(a) <= len(q):
            continue
        rk = a.rank(pct=True)
        z = ((rk.loc[posmap[q.block_id].values].mean() - rk.mean())
             / max(rk.std() * math.sqrt((1 / len(q)) * (1 - len(q) / len(a))), 1e-9))
        if z < -3:
            low.append(n)
    log('stage 2: %d neighbourhoods with improbably low 2005 counts in the '
        'draw (z<-3) %s' % (len(low), low))

    segs = sessions(s, log)
    m0 = np.where(comp, m, 0)
    muF = glm(Z[comp], m[comp], 1.025 ** m[comp], ZF)
    for _ in range(2):
        Yi, wt, info, a = impute_lost(s, segs, muF[pos], np.nan_to_num(Y), m0, comp, log
                                      if _ else (lambda *_: None))
        muF = glm(Z, Yi[:, 0], wt, ZF)
    P = Pop(f, s, pos, wt, info)
    P.cw = np.zeros(len(s))
    P.cw[comp] = a
    ix = {c: i for i, c in enumerate(names)}
    mus, est, var = {}, {}, {}
    for c in names[1:]:
        mus[c] = glm(Z, Yi[:, ix[c]], wt, ZF)
        est[c], var[c] = P.total(Yi[:, ix[c]], mus[c])

    def ratio(nu, de):
        R = est[nu] / est[de]
        z = (Yi[:, ix[nu]] - mus[nu][pos]) - R * (Yi[:, ix[de]] - mus[de][pos])
        _, v = P.total(z, mus[de], resid=True)
        return R, math.sqrt(v) / est[de]
    res = {}
    for q, c in (('live_trees', 'live'), ('dead_and_stumps', 'dead'),
                 ('large_trees', 'large'), ('planetree_live', 'plane')):
        res[q] = (est[c], math.sqrt(var[c]))
    e, v = P.total(Yi[:, ix['live']], mus['live'], boroughs=['Manhattan'])
    res['manhattan_live'] = (e, math.sqrt(v))
    res['mean_dbh_in'] = ratio('dsum', 'dcnt')
    for q, c in (('poor_condition_pct', 'poor'), ('oak_pct', 'oak')):
        r, se = ratio(c, 'live')
        res[q] = (100 * r, 100 * se)
    out = {}
    for q in QUANT:
        e, se = res[q]
        h = Z95 * SE_INFLATE.get(q, SE_INFLATE_OTHER) * se
        lo, hi = e - h, e + h
        if q in ('dead_and_stumps', 'large_trees', 'planetree_live',
                 'poor_condition_pct', 'oak_pct') and e > 0:
            k = math.exp(h / e)         # log scale for skewed quantities
            lo, hi = e / k, e * k
        out[q] = (e, max(lo, 0.), hi)
    return out


def main():
    d, o = sys.argv[1], sys.argv[2]
    f = pd.read_csv(os.path.join(d, 'frame_blocks.csv'), keep_default_na=False)
    f['trees_2005'] = pd.to_numeric(f.trees_2005)
    s = pd.read_csv(os.path.join(d, 'sample_blocks.csv'), keep_default_na=False)
    t = pd.read_csv(os.path.join(d, 'trees.csv'), dtype={'tree_id': str})
    t['condition'] = t.condition.astype(object)
    t['tree_id'] = t.tree_id.str.zfill(7)
    out = estimate(f, s, t, log=lambda *a: print(*a, file=sys.stderr))
    with open(o, 'w', encoding='utf-8') as h:
        h.write('quantity,estimate,ci_low,ci_high\n')
        for q in QUANT:
            h.write('%s,%.6f,%.6f,%.6f\n' % ((q,) + out[q]))


if __name__ == '__main__':
    main()
