#!/usr/bin/env python3
"""Estimate eight street-tree population quantities from one season's files.

usage: python3 estimate.py <season_dir> <out.csv>      (see METHODS.md)
"""
import sys
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import numpy as np
import pandas as pd
from scipy import stats

QUANT = ['live_trees', 'dead_and_stumps', 'mean_dbh_in', 'large_trees',
         'poor_condition_pct', 'planetree_live', 'manhattan_live', 'oak_pct']
N1 = {'Manhattan': 16, 'Bronx': 20, 'Brooklyn': 28, 'Queens': 32, 'Staten Island': 12}
VARS = ['live', 'ds', 'dsum', 'dn', 'large', 'poor', 'plane', 'oak']
ESS = 0.35            # smallest effective share of blocks left by the selection weights
SFLOOR = 0.35        # inverse weights are frozen where P(session survives) falls below this
UNITS = {'inch': 1.0, 'cm': 2.54, 'circ': np.pi}
EDGES = np.array([-1, 0, 1, 2, 4, 6, 9, 13, 19, 29, 1e9])     # bins of trees_2005
NB = len(EDGES) - 1


# ------------------------------------------------------------------ reading
def read(d):
    f = pd.read_csv(os.path.join(d, 'frame_blocks.csv'), encoding='utf-8-sig')
    s = pd.read_csv(os.path.join(d, 'sample_blocks.csv'), encoding='utf-8-sig')
    t = pd.read_csv(os.path.join(d, 'trees.csv'), encoding='utf-8-sig',
                    keep_default_na=False, dtype={'species': str, 'condition': str, 'status': str})
    f = f.drop_duplicates('block_id').reset_index(drop=True)
    f['trees_2005'] = pd.to_numeric(f.trees_2005, errors='coerce').fillna(0)
    s = s.drop_duplicates('block_id')
    s = s[s.block_id.isin(f.block_id)].sort_values('block_id').reset_index(drop=True)
    x = f.set_index('block_id')
    s['x'] = s.block_id.map(x.trees_2005).astype(float)
    s['nta'] = s.block_id.map(x.nta)
    s['borough'] = s.block_id.map(x.borough)
    s['done'] = s.disposition.astype(str).str.strip().str.lower().eq('completed')
    t['dbh_in'] = pd.to_numeric(t.dbh_in, errors='coerce').fillna(0)
    t['tree_id'] = pd.to_numeric(t.tree_id, errors='coerce').fillna(-1).astype(np.int64)
    for c in ('status', 'species', 'condition'):
        t[c] = t[c].astype(str).str.strip()
    return f, s, t


# ------------------------------------------------------------------ stage 1
def pps(ids, size, n):
    """certainty set, inclusion probabilities, and the systematic part"""
    ids = np.asarray(ids)
    size = np.asarray(size, float)
    left = np.ones(len(ids), bool)
    k = n
    while k > 0 and left.any():
        q = left & (size >= size[left].sum() / k)
        if not q.any():
            break
        left &= ~q
        k -= int(q.sum())
    pi = np.ones(len(ids))
    if k > 0 and left.any():
        pi[left] = k * size[left] / size[left].sum()
    return pi, left, max(k, 0)


def start_share(size, left, k, chosen):
    """share of random starts of the systematic draw that give the chosen set"""
    if (~chosen[~left]).any():
        return 0.0
    if k == 0:
        return float(not chosen[left].any())
    sz = size[left].astype(float)
    hi = np.cumsum(sz)
    step = hi[-1] / k
    br = np.unique(np.concatenate([[0, step], np.mod(hi, step)]))
    mid, wid = (br[1:] + br[:-1]) / 2, np.diff(br)
    ok = 0.0
    want = chosen[left]
    for r, w in zip(mid, wid):
        if w < 1e-9:
            continue
        idx = np.searchsorted(hi, r + step * np.arange(k), side='right')
        got = np.zeros(len(sz), bool)
        got[np.minimum(idx, len(sz) - 1)] = True
        if (got == want).all():
            ok += w
    return ok / step


def stage1(f, s):
    g = f.groupby(['borough', 'nta']).trees_2005.agg(N='size', X='sum').reset_index()
    sel = set(s.nta)
    ll, res, info = {}, {}, {}
    for m in ('X', 'N'):
        parts = []
        ll[m] = 0.0
        for b, h in g.groupby('borough'):
            h = h.sort_values('nta').reset_index(drop=True)
            ch = h.nta.isin(sel).values
            n = int(ch.sum()) or N1.get(b, 1)
            pi, left, k = pps(h.nta, h[m], n)
            sh = start_share(h[m].values, left, k, ch)
            info[(b, m)] = sh
            # fall-back score when the exact set cannot be reproduced
            p = np.clip(pi, 1e-3, 1 - 1e-3)
            soft = np.sum(np.where(ch, np.log(p), np.log(1 - p)))
            ll[m] += np.log(sh) if sh > 0 else -50.0 + soft
            parts.append(h.assign(pi=pi, cert=~left))
        res[m] = pd.concat(parts, ignore_index=True)
    best = 'X' if ll['X'] >= ll['N'] else 'N'
    return best, res[best], ll, info


# ------------------------------------------------------------------ units
def find_units(a, r0):
    """a: live trees of one neighbourhood. returns name of unit and scores"""
    e = a.dbh_in.values.astype(float)
    rated = (a.condition != '').values
    sc = {}
    for nm, k in UNITS.items():
        d = np.round(e / k)
        big = (d >= 18) & (d <= 60)
        p = np.where(big, 0.995, r0)
        l_one = np.where(rated, np.log(p), np.log(1 - p))
        if k > 1:                                         # rounding can cross the 18 in limit
            near = np.abs(e / k - 18) < 0.75
            l_one = np.where(near, np.maximum(l_one, np.log(0.3)), l_one)
        l_rate = l_one.sum()
        pos = e > 0
        on = np.round(d * k) == e
        l_lat = np.where(on[pos], np.log(0.98 * k), np.log(0.02)).sum() if k > 1 else 0.0
        l_lat = np.logaddexp(l_lat, 0.0) - np.log(2)      # entries may not be on the lattice
        md = np.mean(np.log(np.maximum(d[pos], 1))) if pos.any() else 2.0
        sc[nm] = l_rate + l_lat - 0.5 * ((md - 2.05) / 0.4) ** 2
    return max(sc, key=sc.get), sc


# ------------------------------------------------------------------ helpers
def ipf(y, w, x_bin, boro, nta, nn, nboro, it=25, kap=150.0):
    """y ~ theta[nta] * m[borough, bin]; borough shapes shrunk to the city shape"""
    m = np.ones((nboro, NB)) * max(np.sum(w * y) / max(np.sum(w), 1e-9), 1e-9)
    th = np.ones(nn)
    tot = max(np.sum(w * y), 1e-9)
    unit = tot / max(np.sum(w), 1e-9)
    cell = boro * NB + x_bin
    for _ in range(it):
        mm = m[boro, x_bin]
        num = np.bincount(nta, w * y, nn)
        den = np.bincount(nta, w * mm, nn)
        th = (num + 2 * unit) / (den + 2 * unit)          # tiny prior: only for the shape fit
        wt = w * th[nta]
        ck = np.bincount(x_bin, w * y, NB)
        cd = np.bincount(x_bin, wt, NB)
        city = (ck + unit * 5) / (cd + 5)
        bk = np.bincount(cell, w * y, nboro * NB).reshape(nboro, NB)
        bd = np.bincount(cell, wt, nboro * NB).reshape(nboro, NB)
        m = np.maximum((bk + kap * city) / (bd + kap), 1e-9 * unit)
    return m


def tilt(xs, base, xf, cap=12.0):
    """weights base*exp(b*log(1+x)) that match the frame mean of log(1+x)"""
    l, target = np.log1p(xs), np.log1p(xf).mean()
    if len(l) < 5 or l.max() <= target or l.min() >= target:
        return base * len(xf) / base.sum()
    b = 0.0
    for _ in range(40):
        e = np.minimum(np.exp(np.clip(b * (l - target), -20, 20)), 1e6)
        v = base * e
        mu = (v * l).sum() / v.sum()
        va = (v * (l - mu) ** 2).sum() / v.sum()
        b += np.clip((target - mu) / max(va, 1e-3), -.5, .5)
        b = np.clip(b, -3, 3)
    # weaken the tilt until the effective number of blocks is acceptable
    for _ in range(60):
        v = base * np.exp(b * (l - target))
        if v.sum() ** 2 / (v ** 2).sum() >= ESS * len(l):
            break
        b *= 0.93
    v = np.minimum(v, cap * np.median(v))
    return v * len(xf) / v.sum()


def conv_run(polys, G):
    """posterior of each block's gap in a run whose gaps sum to G"""
    k = len(polys)
    pre = [np.array([1.0])]
    for p in polys:
        pre.append(np.convolve(pre[-1], p)[:G + 1])
    suf = [np.array([1.0])]
    for p in reversed(polys):
        suf.append(np.convolve(suf[-1], p)[:G + 1])
    suf = suf[::-1]
    out = []
    for j in range(k):
        rest = np.convolve(pre[j], suf[j + 1])[:G + 1]
        rest = np.concatenate([rest, np.zeros(G + 1 - len(rest))])
        post = polys[j][:G + 1] * rest[G - np.arange(min(len(polys[j]), G + 1))]
        t = post.sum()
        out.append(post / t if t > 0 else None)
    return out


# ------------------------------------------------------------------ main
def analyse(d, mode='aipw', verbose=False):
    f, s, t = read(d)
    dia = {}
    # --- duplicates
    t = t[t.block_id.isin(s.block_id[s.done])]
    n0 = len(t)
    dupb = t[t.duplicated(['block_id', 'tree_id'])].block_id.nunique()
    t = t.drop_duplicates(['block_id', 'tree_id']).sort_values(['block_id', 'tree_id']).reset_index(drop=True)
    dia['dup_records'], dia['dup_blocks'] = n0 - len(t), dupb
    # --- stage 1
    best, st1, ll, info = stage1(f, s)
    dia['stage1'] = (best, ll, info)
    # --- index
    boros = sorted(f.borough.unique())
    ntas = sorted(s.nta.unique())
    ni = {n: i for i, n in enumerate(ntas)}
    bi = {b: i for i, b in enumerate(boros)}
    nn, nbo = len(ntas), len(boros)
    s['i'] = s.nta.map(ni)
    s['b'] = s.borough.map(bi)
    s['k'] = np.searchsorted(EDGES, s.x.values, side='left') - 1
    st1 = st1[st1.nta.isin(ni)].copy()
    st1['i'] = st1.nta.map(ni)
    st1 = st1.sort_values('i').reset_index(drop=True)
    nb = st1.borough.map(bi).values
    t['i'] = t.block_id.map(s.set_index('block_id').i)
    # --- units
    live = t.status.eq('Alive').values
    small = live & (t.dbh_in.values >= 1) & (t.dbh_in.values < 18)
    r0 = float(np.clip((t.condition.values[small] != '').mean() if small.any() else .2, .02, .9))
    unit = {}
    k_unit = np.ones(nn)
    for i, a in t[live].groupby('i'):
        nm, sc = find_units(a, r0)
        unit[ntas[i]] = (nm, sc)
        k_unit[i] = UNITS[nm]
    dia['units'] = {n: u for n, u in unit.items() if u[0] != 'inch'}
    dia['unit_scores'] = unit
    dbh = np.round(t.dbh_in.values / k_unit[t.i.values])
    valid = live & (dbh >= 1) & (dbh <= 60)
    big = live & (dbh >= 18) & (dbh <= 60)
    oth = live & ~big
    # --- rating
    rated = live & t.condition.isin(['Good', 'Fair', 'Poor']).values
    Kb = big.sum() / max((big & rated).sum(), 1)
    Ko = oth.sum() / max((oth & rated).sum(), 1)
    dia['rating'] = (Kb, Ko, np.unique(np.diff(np.where(rated[oth])[0]), return_counts=True))
    poor = rated & t.condition.eq('Poor').values
    sp = np.array(t.species.tolist(), dtype=object)
    Y = np.column_stack([live, ~live, np.where(valid, dbh, 0), valid, valid & (dbh >= 24),
                         poor * np.where(big, Kb, Ko),
                         live & (sp == 'Platanus x acerifolia'),
                         live & np.array([str(a).startswith('Quercus') for a in sp], bool)]).astype(float)
    # --- block level
    s['r'] = np.arange(len(s))
    row = t.block_id.map(s.set_index('block_id').r).values
    nV, nS = len(VARS), len(s)
    y = np.column_stack([np.bincount(row, Y[:, v], nS) for v in range(nV)])
    T = np.bincount(row, minlength=nS).astype(int)
    I, Bo, K, done = s.i.values, s.b.values, s.k.values, s.done.values
    x = s.x.values
    # --- running numbers: runs of blocks without inventory and their gaps
    no = (t.tree_id % 10000).values
    lo = np.full(nS, 10 ** 9)
    hi = np.zeros(nS, int)
    np.minimum.at(lo, row, no)
    np.maximum.at(hi, row, no)
    runs = []                                   # (rows, gap or None)
    for i in range(nn):
        last, pend = 0, []
        for j in np.where(I == i)[0]:
            if not done[j]:
                pend.append(j)
            elif T[j] > 0:
                if pend:
                    runs.append((pend, max(int(lo[j]) - last - 1, 0)))
                last, pend = max(int(hi[j]), last), []
        if pend:
            runs.append((pend, None))
    sure = np.zeros(nn)                         # blocks certainly without a session
    for p, G in runs:
        if G is not None:
            sure[I[p[0]]] += max(len(p) - G, 0)
    dia['sure_passed'] = {ntas[i]: int(sure[i]) for i in range(nn) if sure[i]}
    dia['runs'] = [(len(p), G) for p, G in runs]
    # --- EM: loss hazard, passing-over probability, E[T | T>=g, x, nta]
    nc = np.where(~done)[0]
    q = np.zeros(nS)                            # P(no session opened)
    for p, G in runs:
        if G == 0:
            q[p] = 1
    pp = np.where(sure[I] > 0, 0.1, 1e-4)
    h = np.full(nn, 0.01)
    if len(nc) == 0:
        h[:] = 0
    gmax = max([G for _, G in runs if G] + [int(T.max()) if len(T) else 1, 1]) + 1
    U = np.arange(1, gmax + 1)
    lx = np.log1p(x)
    dn = np.where(done)[0]
    gp = {}
    eg = np.zeros(nS)
    dkern = 0.5 ** (np.abs(np.arange(NB)[:, None] - np.arange(NB)[None, :]) * 2.0)
    th = np.ones(nn)
    for rep in range(12 if len(nc) else 1):
        w = np.zeros(nS)
        w[dn] = np.minimum((1 - h[I[dn]]) ** (-T[dn].astype(float)), 25.0)
        if rep in (0, 1, 3, 6, 11):
            m = ipf(T.astype(float), w, K, Bo, I, nn, nbo)
            mm = m[Bo, K]
            a1, a2 = np.bincount(I, w * T, nn), np.bincount(I, w * mm, nn)
            th = (a1 + 20) / (a2 + 20)
            # survival of T given x-bin and borough, on the scale T/theta kept discrete
            surv = np.zeros((nbo, NB, gmax + 2))
            mrl = np.zeros((nbo, NB, gmax + 2))
            for b in range(nbo):
                for k in range(NB):
                    ww = w[dn] * dkern[k, K[dn]] * np.where(Bo[dn] == b, 1.0, 0.15)
                    pm = np.bincount(np.minimum(T[dn], gmax), ww, gmax + 2)
                    pm = pm / max(pm.sum(), 1e-12)
                    sv = np.cumsum(pm[::-1])[::-1]          # P(T>=u)
                    cs = np.cumsum((pm * np.arange(gmax + 2))[::-1])[::-1]
                    surv[b, k] = sv
                    # light prior: residual life of 4 records where few donors are left
                    mrl[b, k] = (cs - sv * np.arange(gmax + 2) + 0.003 * 4) / (sv + 0.003)
        # posterior of pass / gap
        tail = {}
        for p, G in runs:
            top = G if G is not None else gmax
            pol = []
            for j in p:
                hh = max(h[I[j]], 1e-7)
                sv = surv[Bo[j], K[j]]
                u = np.arange(1, top + 1)
                sc = np.clip(np.round(u / th[I[j]]).astype(int), 1, gmax + 1)
                po = np.empty(top + 1)
                po[0] = pp[j]
                po[1:] = (1 - pp[j]) * hh * (1 - hh) ** (u - 1) * np.maximum(sv[sc], 1e-7)
                pol.append(po)
            if G is None:
                post = [po / po.sum() for po in pol]
            elif G == 0:
                post = [np.array([1.0])] * len(p)
            else:
                post = conv_run(pol, G)
            for j, po in zip(p, post):
                if po is None:
                    po = np.zeros(top + 1)
                    po[max(1, round(top / len(p)))] = 1.0
                gp[j] = po
                q[j] = po[0]
                eg[j] = (po * np.arange(len(po))).sum()
        if not len(nc):
            break
        # hazard: gamma-Poisson empirical Bayes over neighbourhoods
        L = np.bincount(I[nc], 1 - q[nc], nn)
        R = np.bincount(I, np.where(done, T, eg), nn)
        h0 = L.sum() / max(R.sum(), 1)
        if h0 > 0:
            ex = h0 * R
            v = max((((L - ex) ** 2).sum() - ex.sum()) / max((ex ** 2).sum(), 1e-9), 0.01)
            al = 1 / v
            h = np.clip((L + al) / (R + al / h0), 0, 0.5)
        else:
            h[:] = 0
        # passing over: logistic in log(1+x), one slope, neighbourhood intercepts
        fl = np.bincount(I[nc], q[nc], nn) > 0.5
        fl &= (sure > 0) | (h0 < 1e-3) | (np.bincount(I[nc], q[nc], nn) > 1.5)
        pp[:] = 1e-4 if h0 > 1e-3 else 1e-3
        if fl.any():
            jj = np.where(fl[I])[0]
            ids, ii = np.unique(I[jj], return_inverse=True)
            zz = lx[jj] - np.log1p(6)
            a = np.full(len(ids), -2.0)
            be, a0 = 1.0, -2.0
            for _ in range(25):
                eta = np.clip(a[ii] + be * zz, -12, 12)
                pr = 1 / (1 + np.exp(-eta))
                W = pr * (1 - pr) + 1e-9
                a += np.clip((np.bincount(ii, q[jj] - pr) - (a - a0)) / (np.bincount(ii, W) + 1), -1, 1)
                a0 = a.mean()
                eta = np.clip(a[ii] + be * zz, -12, 12)
                pr = 1 / (1 + np.exp(-eta))
                W = pr * (1 - pr) + 1e-9
                be += np.clip(((q[jj] - pr) * zz).sum() / ((W * zz * zz).sum() + 1), -.5, .5)
            pp[jj] = np.clip(1 / (1 + np.exp(-np.clip(a[ii] + be * zz, -12, 12))), 1e-4, .999)
    dia['hazard'] = (h, q)
    dia['lost'] = float((1 - q[nc]).sum())
    dia['passed'] = float(q[nc].sum())
    dia['passed_by_nta'] = {ntas[i]: round(float(z), 1) for i, z in
                            enumerate(np.bincount(I[nc], q[nc], nn)) if z > .5}
    # --- values for the lost blocks
    w = np.zeros(nS)
    w[dn] = np.minimum((1 - h[I[dn]]) ** (-T[dn].astype(float)), 25.0)
    wT = np.bincount(I, w * T, nn)
    bT = np.bincount(Bo, w * T, nbo)
    comp = np.zeros((nn, nV))
    cloo = np.zeros((nS, nV))
    for v in range(nV):
        cb = np.bincount(Bo, w * y[:, v], nbo) / np.maximum(bT, 1e-9)
        wy = np.bincount(I, w * y[:, v], nn)
        comp[:, v] = (wy + 30 * cb[nb]) / (wT + 30)
        # the block itself is left out of the composition used in its own correction
        cloo[:, v] = (np.maximum(wy[I] - w * y[:, v], 0) + 30 * cb[Bo]) / (np.maximum(wT[I] - w * T, 0) + 30)

    def EY(j, u):
        """expected T of block j given that T >= u"""
        sc = np.clip(np.round(u / th[I[j]]).astype(int), 0, gmax + 1)
        return u + mrl[Bo[j], K[j]][sc] * th[I[j]]

    # imputed version
    yi = y.copy()
    for j in nc:
        po = gp[j]
        if len(po) > 1 and po[1:].sum() > 0:
            u = np.arange(1, len(po))
            yi[j] = (po[1:] * EY(j, u)).sum() / po[1:].sum() * comp[I[j]]
    # augmented inverse-probability version (pseudo-values)
    ya = y.copy()
    if len(nc) and h.max() > 0:
        for j in range(nS):
            hh = h[I[j]]
            c = cloo[j]
            top = T[j] if done[j] else len(gp[j]) - 1
            if top < 1:
                continue
            u = np.arange(1, top + 1)
            S = (1 - hh) ** u.astype(float)
            act = S >= SFLOOR
            S = np.where(act, S, S[act][-1] if act.any() else 1.0)
            e = EY(j, u)
            e = e[:, None] * c
            S = S[:, None]
            cum = np.cumsum(np.where(act[:, None], hh * e / S, 0.0), axis=0)
            if done[j]:
                ya[j] = y[j] / S[-1] - cum[-1]
            else:
                po = gp[j][1:]
                if po.sum() > 0:
                    ya[j] = (po[:, None] * (e / S - cum)).sum(0) / po.sum()
    yh = {'aipw': ya, 'imp': yi, 'ipw': y}[mode]
    ww = np.where(done, 1.0, 1 - q)
    if mode == 'ipw':
        ww = w
    # --- neighbourhood totals: ratio to a curve in trees_2005
    fr = f.copy()
    fr['b'] = fr.borough.map(bi)
    fr['k'] = np.searchsorted(EDGES, fr.trees_2005.values, side='left') - 1
    fr['i'] = fr.nta.map(ni).fillna(-1).astype(int)
    ins = fr.i.values >= 0
    pi = st1.pi.values
    Ni = st1.N.values.astype(float)
    n_ass = np.bincount(I, minlength=nn).astype(float)
    # --- test of the stage 2 draw against the frame, and selection weights where it fails
    z2 = np.zeros(nn)
    for i, gg in fr[ins].groupby('i'):
        rk = pd.Series(stats.rankdata(gg.trees_2005), index=gg.block_id)
        a, N_ = n_ass[i], len(gg)
        if a < N_:
            sd = np.sqrt(np.var(rk.values, ddof=1) / a * (1 - a / N_))
            z2[i] = (rk[s.block_id.values[I == i]].mean() - (N_ + 1) / 2) / max(sd, 1e-9)
    dia['stage2_z'] = dict(zip(ntas, z2))
    zbad = z2 < (-1.5 if (z2 < -2.5).mean() > 0.1 else -2.8)
    dia['favoured'] = [ntas[i] for i in np.where(zbad)[0]]
    npass = np.bincount(I, q * ~done, nn)
    fx = {i: g_.trees_2005.values.astype(float) for i, g_ in fr[ins].groupby('i')}
    vv = np.ones(nS)
    for i in np.where(zbad | (npass > 0.5))[0]:
        r_ = np.where((I == i) & (ww > 1e-3))[0]
        if len(r_):
            v = tilt(x[r_], ww[r_], fx[i]) / ww[r_]
            vv[r_] = v * ww[r_].sum() / (v * ww[r_]).sum()
    ww = ww * vv
    tot = np.zeros((nn, nV))
    infl = np.zeros((nS, nV))
    res_c = np.zeros((nS, nV))
    Mb = np.zeros((nbo, nV))
    Mi = np.zeros((nn, nV))
    for v in range(nV):
        m = ipf(np.maximum(yi[:, v], 0), np.where(done, 1.0, 1 - q) * vv, K, Bo, I, nn, nbo)
        mf = m[fr.b.values, fr.k.values]
        if v == 0:
            Mlive = mf
        Mi[:, v] = np.bincount(fr.i.values[ins], mf[ins], nn)
        Mb[:, v] = np.bincount(fr.b.values, mf, nbo)
        ms = m[Bo, K]
        den = np.maximum(np.bincount(I, ww * ms, nn), 1e-12)
        thv = np.bincount(I, ww * yh[:, v], nn) / den
        tot[:, v] = thv * Mi[:, v]
        infl[:, v] = ww * (yh[:, v] - thv[I] * ms) * (Mi[:, v] / den)[I]
        res_c[:, v] = np.sqrt(w) * (y[:, v] - thv[I] * ms) * done
    # --- stage 1 estimator: borough ratio to the curve totals
    G = np.zeros((nbo, nV))
    est_b = np.zeros((nbo, nV))
    cov_b = np.zeros((nbo, nV, nV))
    parts = {}
    for b in range(nbo):
        z = np.where(nb == b)[0]
        if not len(z):
            continue
        Hy, Hm = (tot[z] / pi[z, None]).sum(0), (Mi[z] / pi[z, None]).sum(0)
        rb = Hy / np.maximum(Hm, 1e-12)
        g_ = Mb[b] / np.maximum(Hm, 1e-12)
        est_b[b] = rb * Mb[b]
        e = (tot[z] - rb * Mi[z]) * g_ / pi[z, None]
        c1 = 1 - pi[z]
        A = (c1[:, None] * e).sum(0) / max(c1.sum(), 1e-12)
        nz = int((c1 > 0).sum())
        V1 = ((e - A) * c1[:, None]).T @ (e - A) * (nz / max(nz - 1, 1))
        V2 = np.zeros((nV, nV))
        for i in z:
            r_ = np.where(I == i)[0]
            R_ = infl[r_] * g_
            a = max((ww[r_] > 0).sum(), 2)
            Vi = R_.T @ R_ * a / (a - 1)
            c_ = res_c[r_] * g_ * (Mi[i] / np.maximum(Mi[i], 1e-12))
            S2 = c_.T @ c_ / max(w[r_].sum() - 1, 1)
            Vf = Vi - Ni[i] * S2                       # finite population correction
            dg = np.diag(Vf).copy()
            floor = 0.15 * np.diag(Vi) if n_ass[i] < Ni[i] else 0.02 * np.diag(Vi)
            if (dg < floor).any():
                Vf = Vi * max(1 - n_ass[i] / Ni[i], .02)
            V2 += Vf / pi[i]
        cov_b[b] = V1 + V2
        parts[b] = (V1, V2, nz)
    E, C = est_b.sum(0), cov_b.sum(0)
    ix = {v: k for k, v in enumerate(VARS)}
    out = {}

    def df_of(gr, only=None):
        num, den = 0.0, 0.0
        for b, (V1, V2, nz) in parts.items():
            if only is not None and b != only:
                continue
            a, c = gr @ V1 @ gr, gr @ V2 @ gr
            num += a + c
            den += a * a / max(nz - 1, 1) + c * c / 200
        return num * num / den if den > 0 else 100.0

    # linearisation leaves out the fitting of curves, hazards and selection weights
    # extrap: share of the live-tree total that lies on block faces with more trees in 2005
    # than any inventoried block face of the same neighbourhood
    xmax = np.zeros(nn)
    np.maximum.at(xmax, I[dn], x[dn])
    fi = fr.i.values[ins]
    far = fr.trees_2005.values[ins] > xmax[fi]
    mf0 = Mlive[ins]
    dep = zbad | (npass > 0.5)
    far_i = np.bincount(fi, mf0 * far, nn) / np.maximum(np.bincount(fi, mf0, nn), 1e-9)
    extrap = float((far_i * dep).mean())
    dia['extrap'] = extrap
    widen = 1.06 + 0.10 * float(np.mean(dep)) + 4.0 * extrap ** 2

    def put(nm, val, gr, cov, only=None, log=False):
        var = max(float(gr @ cov @ gr), 0.0)
        se = np.sqrt(var) * widen * (1.12 if nm == 'planetree_live' else 1.0)
        tq = stats.t.ppf(.975, max(df_of(gr, only), 3))
        if log and val > 0:
            r = tq * se / val
            out[nm] = (val, val * np.exp(-r), val * np.exp(r), se)
        else:
            out[nm] = (val, max(val - tq * se, 0), val + tq * se, se)

    def unitv(v):
        g_ = np.zeros(nV)
        g_[ix[v]] = 1
        return g_

    def ratio(a, b_, mul):
        r = E[ix[a]] / max(E[ix[b_]], 1e-9)
        return mul * r, mul * (unitv(a) - r * unitv(b_)) / max(E[ix[b_]], 1e-9)

    put('live_trees', E[0], unitv('live'), C)
    put('dead_and_stumps', E[1], unitv('ds'), C)
    put('mean_dbh_in', *ratio('dsum', 'dn', 1.), C)
    put('large_trees', E[ix['large']], unitv('large'), C, log=True)
    put('poor_condition_pct', *ratio('poor', 'live', 100.), C, log=True)
    put('planetree_live', E[ix['plane']], unitv('plane'), C, log=True)
    mb = bi.get('Manhattan', 0)
    put('manhattan_live', est_b[mb, 0], unitv('live'), cov_b[mb], only=mb)
    put('oak_pct', *ratio('oak', 'live', 100.), C, log=True)
    dia['parts'] = parts
    return out, dia


def fallback(d):
    """plain expansion by neighbourhood and borough, used only if analyse() fails"""
    f, s, t = read(d)
    t = t.drop_duplicates(['block_id', 'tree_id'])
    c = s[s.done]
    al = t.status.eq('Alive')
    ok = al & t.dbh_in.between(1, 60)
    t = t.assign(live=al, ds=~al, dsum=t.dbh_in.where(ok, 0), dn=ok, large=ok & (t.dbh_in >= 24),
                 pl=al & t.species.eq('Platanus x acerifolia'), oak=al & t.species.str.startswith('Quercus'))
    v = ['live', 'ds', 'dsum', 'dn', 'large', 'pl', 'oak']
    y = t.groupby('block_id')[v].sum().reindex(c.block_id).fillna(0).astype(float)
    y['b'] = c.borough.values
    m = y.groupby('b')[v].mean().mul(f.groupby('borough').size(), axis=0).fillna(0)
    T = m.sum()
    rt = t[al & (t.condition != '')]
    big = rt.dbh_in.between(18, 60)
    nb_ = (al & t.dbh_in.between(18, 60)).sum()
    pr = 100 * (nb_ * rt.condition[big].eq('Poor').mean() + (al.sum() - nb_)
                * rt.condition[~big].eq('Poor').mean()) / max(al.sum(), 1)
    vals = dict(live_trees=(T.live, .06), dead_and_stumps=(T.ds, .12),
                mean_dbh_in=(T.dsum / max(T.dn, 1), .06), large_trees=(T.large, .2),
                poor_condition_pct=(pr if np.isfinite(pr) else 5.0, .2), planetree_live=(T.pl, .25),
                manhattan_live=(m.live.get('Manhattan', 0.0), .1), oak_pct=(100 * T.oak / max(T.live, 1), .15))
    return {k: (a, a * (1 - r), a * (1 + r)) for k, (a, r) in vals.items()}


def write(path, out):
    with open(path, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('quantity,estimate,ci_low,ci_high\n')
        for nm in QUANT:
            e, lo, hi = out[nm][:3]
            lo, hi = min(lo, e), max(hi, e)
            fh.write('%s,%.6f,%.6f,%.6f\n' % (nm, e, lo, hi))


def main():
    try:
        out, dia = analyse(sys.argv[1])
        if not all(np.isfinite(out[q][:3]).all() for q in QUANT):
            raise ValueError('non-finite estimate')
    except Exception as ex:                       # never leave a season without a file
        print('fallback:', repr(ex))
        out, dia = fallback(sys.argv[1]), {}
    write(sys.argv[2], out)
    if len(sys.argv) > 3:
        for k, v in dia.items():
            print(k, v)
    return 0


if __name__ == '__main__':
    sys.exit(main())
