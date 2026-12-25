#!/usr/bin/env python3
"""Street-tree sample inventory: one season's files -> eight population estimates.
Usage: python3 estimate.py SEASON_DIR OUT_CSV      (see METHODS.md)"""
import os
import sys
import numpy as np
import pandas as pd
from scipy import stats

N_SELECT = {'Manhattan': 16, 'Bronx': 20, 'Brooklyn': 28, 'Queens': 32, 'Staten Island': 12}
UNITS = {'inch': 1.0, 'cm': 2.54, 'circ': np.pi}
COLS = ['live', 'deadstump', 'diam_n', 'diam_sum', 'large', 'poor', 'plane', 'oak']
A_NTA = 20.0      # extra donor weight of a block face of the same neighbourhood
BW = 0.35         # donor kernel bandwidth on log(1 + trees_2005)
EXTRA = {'dead_and_stumps': 1.12, 'planetree_live': 1.10}   # from the simulations, see METHODS.md
QUANT = ['live_trees', 'dead_and_stumps', 'mean_dbh_in', 'large_trees',
         'poor_condition_pct', 'planetree_live', 'manhattan_live', 'oak_pct']


# ---------------------------------------------------------------- stage 1
def inclusion(size, n):
    """Certainty rule + PPS. Returns pi, mask of certainty units."""
    size = np.asarray(size, float)
    cert = np.zeros(len(size), bool)
    k = n
    while k > 0:
        c = ~cert & (size * k >= size[~cert].sum())
        if not c.any():
            break
        cert |= c
        k = n - cert.sum()
    pi = np.ones(len(size))
    if k > 0:
        pi[~cert] = size[~cert] * k / size[~cert].sum()
    return np.minimum(pi, 1.0), cert


def prob_of_set(size, n, chosen):
    """Probability (over the random start) that the protocol's systematic
    selection with these sizes gives exactly the set `chosen`."""
    pi, cert = inclusion(size, n)
    if not chosen[cert].all():
        return 0.0
    hi = np.cumsum(pi[~cert])
    lo = hi - pi[~cert]
    k = int(round(hi[-1])) if len(hi) else 0
    s = chosen[~cert]
    if s.sum() != k:
        return 0.0
    if k == 0:
        return 1.0
    # the j-th selected unit must hold start + j, 0 <= start < 1
    j = np.arange(k)
    return float(max(0.0, min(1.0, (hi[s] - j).min()) - max(0.0, (lo[s] - j).max())))


# ---------------------------------------------------------------- diameters
def detect_units(live, k_guess):
    """Unit of the diameter entries, by neighbourhood: likelihood of which trees
    were rated (all with true diameter 18-60 in) + a tempered size-distribution term."""
    e = live.dbh_in.to_numpy(float)
    rated = live.condition.notna().to_numpy()
    codes, names = pd.factorize(live.nta, sort=True)
    ll = {}
    for u, f in UNITS.items():
        d = np.round(e / f)
        p = np.where((d >= 18) & (d <= 60), 0.98, 1.0 / k_guess)
        ll[u] = np.bincount(codes, np.where(rated, np.log(p), np.log(1 - p)), len(names))
    us = list(UNITS)
    best = np.argmax([ll[u] + (0 if u == 'inch' else -3) for u in us], axis=0)
    for _ in range(3):
        base = best[codes] == 0
        if base.sum() < 500:
            break
        lx = np.log(e[base & (e > 0) & (e <= 60)])
        mu, sd = lx.mean(), lx.std()
        tot = []
        for u in us:
            le = np.log(np.maximum(e, 1)) - np.log(UNITS[u])
            t = np.where((e > 0) & (e / UNITS[u] <= 60), -0.5 * ((le - mu) / sd) ** 2, 0.0)
            tot.append(ll[u] + 0.1 * np.bincount(codes, t, len(names)) - (0 if u == 'inch' else 3))
        new = np.argmax(tot, axis=0)
        if (new == best).all():
            break
        best = new
    return {n: us[b] for n, b in zip(names, best)}


def refine_units(live, unit):
    """The rating list is exactly periodic only if every unit is right: switch the unit of
    a neighbourhood when that removes departures from the constant interval."""
    e = live.dbh_in.to_numpy(float)
    rated = live.condition.notna().to_numpy()
    codes, names = pd.factorize(live.nta, sort=True)
    big = {u: (np.round(e / f) >= 18) & (np.round(e / f) <= 60) for u, f in UNITS.items()}
    cur = np.select([live.nta.map(unit).to_numpy() == u for u in UNITS], list(big.values()))
    cur = cur.astype(bool)

    def misfit(b):
        g = np.diff(np.flatnonzero(rated[~b]))
        return (len(g) - np.bincount(g).max() if len(g) else 0) + 2 * int((b & ~rated).sum())
    unit = dict(unit)
    m0 = misfit(cur)
    for _ in range(10):
        if m0 == 0:
            break
        best = None
        for i, n in enumerate(names):
            q = codes == i
            for u in UNITS:
                if u != unit[n] and (big[u][q] != cur[q]).any():
                    m = misfit(np.where(q, big[u], cur))
                    if m < m0 and (best is None or m < best[0]):
                        best = (m, n, u, q)
        if best is None:
            break
        m0, n, u, q = best
        unit[n] = u
        cur = np.where(q, big[u], cur)
    return unit


def rating_weights(live):
    """Expansion weight of each rated tree; returns weights and diagnostic."""
    big = live.d.between(18, 60).to_numpy()
    rated = live.condition.notna().to_numpy()
    w = np.where(rated, 1.0, 0.0)
    oth = np.flatnonzero(~big)
    pos = np.flatnonzero(rated[oth])
    info = {'big_unrated': int((big & ~rated).sum())}
    if len(pos) < 2:
        return w * (len(live) / max(1, rated.sum())), dict(info, k=None, exact=False)
    gaps = np.diff(pos)
    k = int(np.bincount(gaps).argmax())
    info.update(k=k, exact=bool((gaps == k).all()))
    if (gaps == k).mean() > 0.9:
        w[oth[pos]] = len(oth) / len(pos)
    else:                                   # interval not constant: local spacing
        g = pd.Series(np.r_[gaps[0], gaps]).rolling(25, center=True, min_periods=1).median()
        w[oth[pos]] = g.to_numpy()
        w[oth[pos]] *= len(oth) / w[oth[pos]].sum()
    if info['big_unrated']:
        w[big & rated] = big.sum() / max(1, (big & rated).sum())
    return w, info


# ---------------------------------------------------------------- lost sessions
def build_runs(s):
    """Runs of not_completed block faces between completed ones, with the number of
    running numbers missing there (-1: after the last completed face, unknown)."""
    runs = []
    for _, h in s.groupby('nta', sort=True):
        prev, cur = 0, []
        for i, done, lo, hi in zip(h.index, h.done, h.lo, h.hi):
            if not done:
                cur.append(i)
                continue
            if cur:
                runs.append((cur, int(max(0, lo - prev - 1))))
            prev, cur = hi, []
        if cur:
            runs.append((cur, -1))
    return runs


def solve_run(G, ell, p):
    """Posterior of (passed over, records used k) for the block faces of one run.
    ell[j,k-1] = P(lost while saving record k); p[j] = P(passed over)."""
    r = len(p)
    if G < 0:
        q = ell * (1 - p)[:, None]
        t = q.sum(1) + p
        return q / t[:, None], p / t
    if G == 0:
        return np.zeros((r, ell.shape[1])), np.ones(r)
    L = np.zeros((r, G + 1))
    m = min(G, ell.shape[1])
    L[:, 1:m + 1] = ell[:, :m] * (1 - p)[:, None]
    if L[:, G].sum() <= 0:
        L[:, G] += 1e-12
    if r == 1:
        T = L.copy()
        T[0, :G] = 0
    else:
        opt = L + 0
        opt[:, 0] = p
        F = [np.eye(1, G + 1)[0]]
        for j in range(r):
            F.append(np.convolve(F[-1], opt[j])[:G + 1])
        B = [np.eye(1, G + 1)[0]]
        for j in range(r - 1, -1, -1):
            B.append(np.convolve(B[-1], opt[j])[:G + 1])
        B = B[::-1]
        T = np.zeros((r, G + 1))
        for j in range(r):
            T[j] = opt[j] * np.convolve(F[j], B[j + 1])[:G + 1][::-1]
    tot = T.sum(1, keepdims=True)
    tot[tot <= 0] = 1
    T = T / tot
    q = np.zeros((r, ell.shape[1]))
    q[:, :m] = T[:, 1:m + 1]
    if G > m:
        q[:, -1] += T[:, m + 1:].sum(1)
    return q, T[:, 0]


def impute(s, Y):
    """Expected tree totals of the block faces whose session was lost.
    Returns per-assigned-face expectation E[Y], E[YY'], weight (0 if passed over)."""
    n = len(s)
    done = s.done.to_numpy()
    di = np.flatnonzero(done)
    M = s.m.to_numpy()[di].astype(int)
    kmax = max(1, M.max())
    lx = np.log1p(s.trees_2005.to_numpy(float))
    ntac, _ = pd.factorize(s.nta, sort=True)
    borc, _ = pd.factorize(s.borough)
    nn = ntac.max() + 1
    runs = build_runs(s)
    miss = np.flatnonzero(~done)
    EY = Y.copy()
    EYY = np.einsum('ij,ik->ijk', Y, Y)
    wt = np.ones(n)
    used = np.bincount(ntac[di], M, nn)
    zero = [r for r in runs if r[1] == 0]
    info = {'runs_zero_gap': len(zero), 'faces_zero_gap': sum(len(r[0]) for r in zero),
            'missing_numbers': sum(max(0, r[1]) for r in runs), 'not_completed': len(miss)}
    if len(miss) == 0:
        return EY, EYY, wt, dict(info, h=0.0, lost=0.0, passed=0.0)
    for r, G in runs:
        used[ntac[r[0]]] += max(0, G)
    # donor kernel
    K = np.exp(-0.5 * ((lx[miss][:, None] - lx[di][None]) / BW) ** 2) + 1e-4
    K *= np.where(ntac[miss][:, None] == ntac[di][None], A_NTA,
                  np.where(borc[miss][:, None] == borc[di][None], 1.0, 0.02))
    order = np.argsort(M)
    Ms = M[order]
    first = np.searchsorted(Ms, np.arange(1, kmax + 1))     # first donor with M >= k
    K = K[:, order]
    loc = {f: a for a, f in enumerate(miss)}
    # passing over: probability by neighbourhood and lower/upper half of trees_2005
    xr = s.groupby('nta').trees_2005.rank(pct=True).to_numpy()
    cell = ntac * 3 + np.digitize(xr, [0.5, 0.8])
    ncell = np.bincount(cell, minlength=3 * nn)
    has0 = np.zeros(nn, bool)
    ppass = np.zeros(n)
    for r, _ in zero:
        has0[ntac[r[0]]] = True
        ppass[r] = 1
    lost = np.zeros(n)
    lost[miss] = 1 - ppass[miss]
    for it in range(8):
        Li = np.bincount(ntac, lost, nn)
        h0 = max(Li.sum() / used.sum(), 1e-7)
        E = h0 * used
        X2 = ((Li - E) ** 2 - E).sum() / max((E ** 2).sum(), 1e-9)   # between-office variance (relative)
        a = min(200.0, 1 / max(X2, 0.005))
        h = np.clip((Li + a) / (used + a / h0), 1e-7, 0.4)
        surv = (1 - h[ntac[di][order]]) ** Ms
        W = K / surv[None]
        W /= W.sum(1, keepdims=True)
        cs = np.cumsum(W[:, ::-1], 1)[:, ::-1]
        S = cs[:, np.minimum(first, len(Ms) - 1)]            # P(M >= k | x)
        hm = h[ntac[miss]][:, None]
        ell = S * hm * (1 - hm) ** np.arange(kmax)[None]
        pc = np.bincount(cell, ppass, 3 * nn)
        nz = np.repeat(has0, 3)
        # overall shape of passing over in the offices that did it, as a weak prior
        p0 = np.array([(pc[c::3] * has0).sum() / max(1, (ncell[c::3] * has0).sum()) for c in range(3)])
        prob = np.where(nz, (pc + 3 * np.tile(p0, nn)) / (ncell + 3), 0.0)
        # offices without a run lacking numbers but with others nearby: tiny probability
        prob = np.clip(np.where(nz, prob, 0.002 if has0.any() else 0.0), 0, 0.98)
        Q = np.zeros((len(miss), kmax))
        for r, G in runs:
            a_ = [loc[f] for f in r]
            q, pp = solve_run(G, ell[a_], prob[cell[r]])
            Q[a_] = q
            ppass[r] = pp
        new = lost.copy()
        new[miss] = 1 - ppass[miss]
        conv = np.abs(new - lost).max()
        lost = new
        if conv < 1e-4 and it > 1:
            break
    # donor probabilities: k known -> donors with M >= k
    qs = np.cumsum(Q / np.maximum(S, 1e-12), 1)              # sum over k <= M_d
    P = W * qs[:, Ms - 1]
    P /= np.maximum(P.sum(1, keepdims=True), 1e-12)
    Yd = Y[di][order]
    EY[miss] = P @ Yd
    EYY[miss] = np.einsum('md,di,dj->mij', P, Yd, Yd, optimize=True)
    wt[miss] = lost[miss]
    return EY, EYY, wt, dict(info, h=h0, lost=float(lost.sum()), passed=float(ppass.sum()),
                             pass_ntas=int(has0.sum()))


# ---------------------------------------------------------------- estimation
def basis(x):
    x = np.asarray(x, float)
    return np.column_stack([np.ones(len(x)), np.minimum(x, 6), np.clip(x - 6, 0, 24),
                            np.maximum(x - 30, 0)])


RAKE = True
RAKE_Z = -1.5         # tilt only samples that fall short of the frame on trees_2005
CAP = 6.0
GFUN = np.sqrt


def tilt(g, w, target, z):
    """Weights w*exp(gamma*g) (sum kept, ratio to the median capped) whose mean of g
    meets the frame mean as closely as the cap allows."""
    if z > RAKE_Z or g.std() == 0:
        return w
    tot = w.sum()

    def f(c):
        e = np.exp(c * (g - np.median(g)))
        v = w * np.clip(e, 1 / CAP, CAP)
        return v * tot / v.sum()
    lo, hi = -6.0, 6.0
    for _ in range(50):
        mid = (lo + hi) / 2
        if (f(mid) @ g) / tot < target:
            lo = mid
        else:
            hi = mid
    return f((lo + hi) / 2)


def nonneg_fit(B, y, w):
    from scipy.optimize import nnls
    sw = np.sqrt(w)
    return nnls(B * sw[:, None], y * sw)[0]


def estimate(frame, sample, trees, method='design', infl=1.05):
    info = {}
    s = sample.drop_duplicates('block_id')[['block_id', 'disposition']].merge(frame, on='block_id')
    s = s.sort_values(['nta', 'block_id']).reset_index(drop=True)
    t = trees
    info['dup_rows'] = int(t.tree_id.duplicated().sum())
    info['dup_faces'] = int(t[t.tree_id.duplicated()].block_id.nunique())
    t = t.drop_duplicates('tree_id').merge(s[['block_id', 'nta', 'borough']], on='block_id')
    t = t.sort_values(['block_id', 'tree_id']).reset_index(drop=True)
    t['dbh_in'] = pd.to_numeric(t.dbh_in, errors='coerce').fillna(0)
    t['num'] = t.tree_id % 10000
    # stage 1
    nt = frame.groupby(['borough', 'nta']).agg(N=('block_id', 'size'), X=('trees_2005', 'sum')).reset_index()
    nt = nt.sort_values(['borough', 'nta']).reset_index(drop=True)
    nt['sel'] = nt.nta.isin(set(s.nta))
    logp = {}
    for c in 'XN':
        ps = {b: prob_of_set(g[c].to_numpy(), N_SELECT.get(b, g.sel.sum()), g.sel.to_numpy())
              for b, g in nt.groupby('borough')}
        logp[c] = sum(np.log(max(v, 1e-9)) for v in ps.values())
        info['stage1_' + c] = {b: round(v, 4) for b, v in ps.items()}
    size = 'N' if logp['N'] > logp['X'] else 'X'
    info['size_used'] = size
    nt['pi'] = 1.0
    for b, g in nt.groupby('borough'):
        nt.loc[g.index, 'pi'] = inclusion(g[size], N_SELECT.get(b, g.sel.sum()))[0]
    # diameters
    live = t[t.status == 'Alive'].copy()
    small = live[(live.dbh_in < 18) & (live.dbh_in > 0)]
    kg = 1 / np.clip(small.condition.notna().mean(), 0.05, 0.5)
    unit = refine_units(live, detect_units(live, kg))
    info['units'] = {n: u for n, u in unit.items() if u != 'inch'}
    f = live.nta.map(unit).map(UNITS).to_numpy()
    live['d'] = np.where(f == 1, live.dbh_in, np.round(live.dbh_in / f))
    info['bad_diameter'] = int((~live.d.between(1, 60)).sum())
    rw, ri = rating_weights(live)
    info['rating'] = ri
    ok = live.d.between(1, 60)
    sp = live.species.fillna('').str.strip()
    z = pd.DataFrame({'block_id': live.block_id, 'live': 1.0, 'diam_n': ok * 1.0,
                      'diam_sum': live.d * ok, 'large': live.d.between(24, 60) * 1.0,
                      'poor': rw * (live.condition == 'Poor'),
                      'plane': (sp == 'Platanus x acerifolia') * 1.0,
                      'oak': sp.str.startswith('Quercus') * 1.0}).groupby('block_id').sum()
    b = t.groupby('block_id').agg(lo=('num', 'min'), hi=('num', 'max'), m=('num', 'size'))
    b['deadstump'] = (t.status != 'Alive').groupby(t.block_id).sum()
    s = s.join(b, on='block_id').join(z, on='block_id')
    s['done'] = s.disposition == 'completed'
    norec = s.done & s.m.isna()
    s[['m'] + COLS] = s[['m'] + COLS].fillna(0.0)
    if norec.any():                      # completed without records: no trees, no numbers used
        s['hi'] = s.groupby('nta').hi.transform(lambda v: v.ffill()).fillna(0)
        s['lo'] = s.lo.fillna(s.hi + 1)
    info['completed_without_records'] = int(norec.sum())
    Y = s[COLS].to_numpy(float)
    EY, EYY, wt, inf2 = impute(s, Y)
    info['sessions'] = inf2
    # favouring: standardised difference in log(1+x) between assigned and all faces
    zs = {}
    fl = np.log1p(frame.trees_2005)
    grp = {n: v.to_numpy() for n, v in fl.groupby(frame.nta)}
    for n, g in s.groupby('nta'):
        a = grp[n]
        if len(g) < len(a) and a.std() > 0:
            zs[n] = (np.log1p(g.trees_2005).mean() - a.mean()) / (
                a.std(ddof=1) * np.sqrt((1 / len(g)) * (1 - len(g) / len(a))))
    info['favour_z'] = {n: round(v, 1) for n, v in zs.items() if v < -2.5}
    info['z_mean_sd'] = (round(float(np.mean(list(zs.values()))), 2), round(float(np.std(list(zs.values()))), 2)) if zs else None

    pim = nt.set_index('nta').pi
    w1 = 1 / s.nta.map(pim).to_numpy()
    Nmap = nt.set_index('nta').N
    w2 = s.nta.map(Nmap / s.groupby('nta').size()).to_numpy()
    # exponential-tilt calibration of each neighbourhood's sample to its frame
    if RAKE:
        gf = GFUN(frame.trees_2005.to_numpy(float))
        target = pd.Series(gf).groupby(frame.nta.to_numpy()).mean()
        gs = GFUN(s.trees_2005.to_numpy(float))
        for n, q in s.groupby('nta').indices.items():
            if len(q) < Nmap[n] or wt[q].sum() < len(q) - 1e-9:
                wt[q] = tilt(gs[q], wt[q], target[n], zs.get(n, 0.0))
    p = len(COLS)
    boroughs = sorted(nt.borough.unique())
    TB = np.zeros((len(boroughs), p))
    CB = np.zeros((len(boroughs), p, p))
    dfb = []
    fx = frame.trees_2005.to_numpy(float)
    fb = frame.borough.to_numpy()
    fn = frame.nta.to_numpy()
    for bi, bo in enumerate(boroughs):
        m = (s.borough == bo).to_numpy()
        x = s.trees_2005.to_numpy(float)[m]
        Bs = basis(x)
        W = wt[m] * w1[m] * w2[m] / (x + 3)
        beta = np.column_stack([nonneg_fit(Bs, EY[m][:, j], W) for j in range(p)])
        mf = fb == bo
        pred = pd.DataFrame(basis(fx[mf]) @ beta).groupby(fn[mf]).sum()
        g = nt[nt.borough == bo].set_index('nta')
        Pall = pred.loc[g.index].to_numpy()
        sel = g.sel.to_numpy()
        pi = g.pi.to_numpy()[sel]
        names = g.index[sel]
        Ps = Pall[sel]
        T = np.zeros((len(names), p))
        V2 = np.zeros((len(names), p, p))
        sn = s.nta.to_numpy()[m]
        yh = Bs @ beta
        num = np.zeros_like(T); den = np.zeros_like(T)
        for i, n in enumerate(names):
            q = sn == n
            num[i] = wt[m][q] @ EY[m][q]
            den[i] = wt[m][q] @ yh[q]
            # a sample whose fitted total is under half of what the frame implies cannot
            # support its own ratio: complete it with prior mass at the borough level
            kap = np.maximum(0.5 * wt[m][q].sum() * Ps[i] / g.N.loc[n] - den[i], 0)
            num[i] += kap
            den[i] += kap
        rb = (num * (Ps / np.maximum(den, 1e-9)) / pi[:, None]).sum(0) / np.maximum((Ps / pi[:, None]).sum(0), 1e-9)
        for i, n in enumerate(names):
            q = np.flatnonzero(sn == n)
            w = wt[m][q]
            r = num[i] / np.maximum(den[i], 1e-9)
            T[i] = r * Ps[i]
            mu = yh[q] * r
            ey, eyy = EY[m][q], EYY[m][q]
            cross = np.einsum('qi,qj->qij', ey, mu)
            R = eyy - cross - cross.transpose(0, 2, 1) + np.einsum('qi,qj->qij', mu, mu)
            nn = max(w.sum(), 1.01)
            nc = max(s.done.to_numpy()[m][q].sum(), 2)
            S2 = np.einsum('q,qij->ij', w * w, R) / max(nn - 1, 1)
            NN = float(g.N.loc[n])
            sc = Ps[i] / np.maximum(den[i], 1e-9) * nn           # ~N, corrected for x mix
            V2[i] = S2 * np.outer(sc, sc) / nc * max(0.0, 1 - nc / NN)
        ns = len(names)
        nr = int((pi < 1).sum())
        # design-based (generalised-ratio) estimator
        a = 1 / pi
        Td = rb * Pall.sum(0) + (a[:, None] * (T - rb * Ps)).sum(0)
        D = a[:, None] * (T - rb * Ps)
        u = np.sqrt(np.maximum(1 - pi, 0))
        cD = D - ((1 - pi)[:, None] * D).sum(0) / max((1 - pi).sum(), 1e-9)
        Vd = (cD * u[:, None]).T @ (cD * u[:, None]) * nr / max(nr - 1, 1) + np.einsum('i,ijk->jk', a, V2)
        # prediction estimator: selected areas as estimated, the others at the borough ratio
        rm = T.sum(0) / np.maximum(Ps.sum(0), 1e-9)
        U = Pall[~sel].sum(0)
        Tm = T.sum(0) + rm * U
        TB[bi] = {'design': Td, 'model': Tm, 'avg': (Td + Tm) / 2}[method]
        CB[bi] = Vd
        dfb.append(max(nr - 1, 1))
    tot = TB.sum(0)
    ix = {c: i for i, c in enumerate(COLS)}

    def lin(num, den=None, boros=None, scale=1.0):
        c = np.zeros(p)
        if den is None:
            c[ix[num]] = 1
            sel = range(len(boroughs)) if boros is None else boros
            est = sum(TB[k][ix[num]] for k in sel)
        else:
            est = scale * tot[ix[num]] / tot[ix[den]]
            c[ix[num]] = scale / tot[ix[den]]
            c[ix[den]] = -est / tot[ix[den]]
            sel = range(len(boroughs))
        v = np.array([c @ CB[k] @ c for k in sel])
        df = v.sum() ** 2 / max((v ** 2 / np.array([dfb[k] for k in sel])).sum(), 1e-30)
        return est, np.sqrt(max(v.sum(), 0)), max(df, 3)
    res = {'live_trees': lin('live'), 'dead_and_stumps': lin('deadstump'),
           'mean_dbh_in': lin('diam_sum', 'diam_n'), 'large_trees': lin('large'),
           'poor_condition_pct': lin('poor', 'live', scale=100), 'planetree_live': lin('plane'),
           'manhattan_live': lin('live', boros=[k for k, v in enumerate(boroughs) if v == 'Manhattan']),
           'oak_pct': lin('oak', 'live', scale=100)}
    out = {}
    for q, (e, se, df) in res.items():
        hw = infl * EXTRA.get(q, 1.0) * stats.t.ppf(0.975, df) * se
        if q in ('live_trees', 'mean_dbh_in', 'manhattan_live') or e <= 0 or se / max(e, 1e-9) > 1:
            lo, hi = e - hw, e + hw
        else:                                   # skewed quantities: interval on the log scale
            lo, hi = e * np.exp(-hw / e), e * np.exp(hw / e)
        if q.endswith('pct'):
            hi = min(hi, 100.0)
        out[q] = (e, max(lo, 0.0), hi)
    info['se'] = {q: v[1] for q, v in res.items()}
    return out, info


def main():
    if len(sys.argv) != 3:
        sys.exit('usage: estimate.py SEASON_DIR OUT_CSV')
    d, outp = sys.argv[1:]
    frame = pd.read_csv(os.path.join(d, 'frame_blocks.csv'))
    sample = pd.read_csv(os.path.join(d, 'sample_blocks.csv'))
    trees = pd.read_csv(os.path.join(d, 'trees.csv'))
    out, info = estimate(frame, sample, trees)
    with open(outp, 'w', encoding='utf-8') as fh:
        fh.write('quantity,estimate,ci_low,ci_high\n')
        for q in QUANT:
            e, lo, hi = out[q]
            fh.write('%s,%.6f,%.6f,%.6f\n' % (q, e, min(lo, e), max(hi, e)))
    for k, v in info.items():
        print(k, v, file=sys.stderr)


if __name__ == '__main__':
    main()
