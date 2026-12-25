"""Estimate eight street-tree totals/means from one season's files.
usage: python3 estimate.py <season directory> <output csv>      (see METHODS.md)"""
import os
import sys
import math
import itertools
import numpy as np
import pandas as pd
from scipy.stats import t as tdist

NSEL = {'Manhattan': 16, 'Bronx': 20, 'Brooklyn': 28, 'Queens': 32, 'Staten Island': 12}
BOR = list(NSEL)
Q = ['live_trees', 'dead_and_stumps', 'mean_dbh_in', 'large_trees',
     'poor_condition_pct', 'planetree_live', 'manhattan_live', 'oak_pct']
# block-level variables
V = ['live', 'dead', 'valid', 'dbh', 'large', 'poor', 'plane', 'oak']
OPT = dict(own=30.0, bor=3.0, bw=0.35, widen=1.0, shr=60.0)


# ---------------------------------------------------------------- stage 1
def certainty(size, n):
    size = np.asarray(size, float)
    cert = np.zeros(len(size), bool)
    while cert.sum() < n and not cert.all():
        new = (~cert) & (size >= size[~cert].sum() / (n - cert.sum()) * (1 - 1e-12))
        if not new.any():
            break
        cert |= new
    return cert


def inclusion(size, n):
    cert = certainty(size, n)
    size = np.asarray(size, float)
    r = n - cert.sum()
    p = np.ones(len(size))
    if r > 0 and (~cert).any():
        p[~cert] = np.minimum(1, size[~cert] * r / size[~cert].sum())
    return p


def start_share(size, n, sel):
    """share of the random starts that give exactly the selection `sel`
    (sizes in ascending order of nta); 0 = the selection is impossible"""
    size = np.asarray(size, float)
    cert = certainty(size, n)
    r = n - cert.sum()
    if sel.sum() != n or (cert & ~sel).any():
        return 0.0
    if r == 0:
        return 1.0
    rem = np.where(~cert)[0]
    c = np.cumsum(size[rem])
    step = c[-1] / r
    pos = np.where(sel[rem])[0]
    k = np.arange(r)
    hi = (c[pos] - k * step).min()
    lo = (c[pos] - size[rem][pos] - k * step).max()
    return max(0.0, min(hi, step) - max(lo, 0.0)) / step


# ---------------------------------------------------------------- diameters
def convert(e, unit):
    e = np.asarray(e, float)
    if unit == 'in':
        return e
    return np.floor(e / (math.pi if unit == 'circ' else 2.54) + 0.5)


def detect_units(live):
    """unit of the diameter entries of each neighbourhood, from (a) which entries
    were all rated, (b) their size, (c) the integers that can occur."""
    out = {}
    allv = np.arange(1, 400)
    att = {'circ': set(np.floor(allv * math.pi + 0.5)), 'cm': set(np.floor(allv * 2.54 + 0.5))}
    score = {}
    for nta, g in live.groupby('nta'):
        e = g.dbh_in.values
        rated = g.rated.values
        ok = e > 0
        s = {}
        if not ok.any():
            out[nta] = 'in'
            continue
        for u in ('in', 'circ', 'cm'):
            d = convert(e, u)
            big = (d >= 18) & (d <= 60)
            ll = np.where(big, np.where(rated, math.log(.98), math.log(.02)),
                          np.where(rated, math.log(.18), math.log(.82))).sum()
            m = np.log(np.maximum(d[ok], 1)).mean()
            ll += -0.5 * ((m - 2.1) / 0.35) ** 2
            # a recording error above 60 in is rare
            ll += (d > 60).sum() * math.log(.003)
            if u != 'in':
                k = math.pi if u == 'circ' else 2.54
                a = np.array([x in att[u] for x in e[ok]])
                l1 = np.where(a, math.log(k * .98), math.log(.03)).sum()
                ll += np.logaddexp(l1 + math.log(.5), math.log(.5))
            else:
                ll += math.log(20)       # prior in favour of the protocol
            s[u] = ll
        score[nta] = s
        out[nta] = max(s, key=s.get)
    return out, score


# ---------------------------------------------------------------- files
def read(d):
    f = pd.read_csv(os.path.join(d, 'frame_blocks.csv'))
    s = pd.read_csv(os.path.join(d, 'sample_blocks.csv'))
    t = pd.read_csv(os.path.join(d, 'trees.csv'), dtype={'species': str, 'condition': str, 'status': str})
    f['nta'] = f.nta.astype(str).str.strip()
    f = f.drop_duplicates('block_id')
    s = s.drop_duplicates('block_id')[['block_id', 'disposition']]
    s = s.merge(f, on='block_id').sort_values('block_id').reset_index(drop=True)
    return f, s, t


def sessions(s, D):
    """classify every block face without an inventory from the running numbers.
    s gets plost (probability the block was a lost session; 0 = passed over)
    and m (records the lost session had opened; nan = unknown)."""
    s['plost'] = np.nan
    s['m'] = np.nan
    done = (s.disposition == 'completed').values
    plost, mm = s.plost.values.copy(), s.m.values.copy()
    mn, mx, x = s['first'].values, s['last'].values, s.trees_2005.values
    N = s.N.values
    info = {}
    for nta, idx in s.groupby('nta').indices.items():
        last, run, runs = 0, [], []
        for i in idx:
            if not done[i]:
                run.append(i)
                continue
            if N[i] == 0:
                continue        # an empty completed block uses no numbers
            gap = max(0, int(mn[i] - last - 1))
            if run:
                runs.append((run, gap))
            run, last = [], mx[i]
        if run:
            runs.append((run, None))
        opened = N[idx].sum() + sum(g or 0 for _, g in runs)
        passing = any(g is not None and g < len(r) for r, g in runs)
        lx = np.log1p(x[idx])
        pl = {i: 1.0 for r, _ in runs for i in r}
        known = [i for r, g in runs if g is not None for i in r]
        if not known and runs:
            # only trailing blocks: pass over leaves no trace, treat few as lost
            passing = len(runs[0][0]) > 3
        if passing:
            for r, g in runs:
                for i in r:
                    pl[i] = 0.0 if g == 0 else (min(1.0, g / len(r)) if g else 0.3)
            for _ in range(15):
                nl = sum(pl.values())
                h = min(.3, (nl + .5) / (opened + 40.0))
                pss = np.array([1 - pl[i] if i in pl else 0.0 for i in idx])

                def q(i):
                    k = np.exp(-0.5 * ((lx - math.log1p(x[i])) / .35) ** 2)
                    return min(.97, max(.01, ((k * pss).sum() + .1) / (k.sum() + .5)))
                for r, g in runs:
                    if g == 0:
                        continue
                    qq = [q(i) for i in r]
                    if g is None or len(r) > 12:
                        cap = len(r) if g is None else g
                        for i, a in zip(r, qq):
                            l = 1 - math.exp(-h * 1.1 * (4.5 + .45 * min(x[i], 40)))
                            pl[i] = (1 - a) * l / ((1 - a) * l + a)
                        tot = sum(pl[i] for i in r)
                        if tot > cap:
                            for i in r:
                                pl[i] *= cap / tot
                        continue
                    acc, tot = np.zeros(len(r)), 0.0
                    for c in itertools.product((0, 1), repeat=len(r)):
                        k = sum(c)
                        if k == 0 or k > g:
                            continue
                        L = h ** k * math.comb(g - 1, k - 1)
                        for a, b in zip(qq, c):
                            L *= (1 - a) if b else a
                        tot += L
                        acc += L * np.array(c)
                    if tot > 0:
                        for i, a in zip(r, acc / tot):
                            pl[i] = a
        for r, g in runs:
            k = sum(pl[i] for i in r)
            for i in r:
                plost[i] = pl[i]
                if g:
                    mm[i] = max(1, round(g / max(1.0, k)))
        info[nta] = (sum(pl.values()), opened, passing)
    s['plost'], s['m'] = plost, mm
    l = np.array([v[0] for v in info.values()])
    e = np.array([v[1] for v in info.values()], float)
    # hazard of a freeze per record, neighbourhood values shrunk to the mean
    h0 = l.sum() / max(1.0, e.sum())
    if h0 > 0:
        tau2 = max(((l - h0 * e) ** 2 - h0 * e).sum() / (e ** 2).sum(), (0.05 * h0) ** 2)
        a = h0 * h0 / tau2
        h = (l + a) / (e + a / h0)
    else:
        h = np.zeros(len(l))
    s['h'] = s.nta.map(dict(zip(info, np.minimum(h, .3)))).values
    return info


# ---------------------------------------------------------------- estimation
def prepare(f, s, t, D):
    t = t[t.block_id.isin(s.block_id[s.disposition == 'completed'])].copy()
    n0 = len(t)
    t['rated'] = t.condition.isin(['Good', 'Fair', 'Poor'])
    t = t.sort_values(['block_id', 'tree_id', 'rated'], ascending=[True, True, False], kind='stable')
    t = t.drop_duplicates(['block_id', 'tree_id'])
    D['duplicate_rows'] = n0 - len(t)
    t = t.merge(s[['block_id', 'nta', 'borough']], on='block_id')
    t['dbh_in'] = pd.to_numeric(t.dbh_in, errors='coerce').fillna(0)
    t['alive'] = t.status == 'Alive'
    units, score = detect_units(t[t.alive])
    D['units'] = {k: v for k, v in units.items() if v != 'in'}
    D['unit_scores'] = score
    t['d'] = t.dbh_in
    for k, v in D['units'].items():
        q = t.nta == k
        t.loc[q, 'd'] = convert(t.dbh_in[q], v)
    a = t.alive.values
    d = t.d.values
    sp = t.species.fillna('').str.strip()
    ok = a & (d >= 1) & (d <= 60)
    big = a & (d >= 18) & (d <= 60)
    other = a & ~big
    rt = t.rated.values
    pos = np.where(rt[other])[0]
    D['gaps_between_rated'] = dict(zip(*[z.tolist() for z in np.unique(np.diff(pos), return_counts=True)]))
    k = other.sum() / max(1, len(pos))
    D['rating_step'], D['big_rated'] = k, (int(big.sum()), int((big & rt).sum()))
    kb = big.sum() / max(1, (big & rt).sum())
    poor = (t.condition == 'Poor').values & a
    y = pd.DataFrame({'block_id': t.block_id.values, 'live': a, 'dead': ~a, 'valid': ok, 'dbh': np.where(ok, d, 0),
                      'large': ok & (d >= 24), 'poor': np.where(big, kb, k) * (poor & rt),
                      'plane': a & (sp == 'Platanus x acerifolia').values,
                      'oak': a & sp.str.startswith('Quercus').values}).astype(float)
    y['block_id'] = t.block_id.values
    y['N'] = 1.0
    y['poor2'] = np.where(other, k * (k - 1), 0) * (poor & rt)
    y = y.groupby('block_id').sum()
    run = t.tree_id % 10000
    y['first'] = run.groupby(t.block_id).min()
    y['last'] = run.groupby(t.block_id).max()
    s = s.merge(y.reset_index(), on='block_id', how='left')
    c = V + ['N', 'poor2', 'first', 'last']
    s[c] = s[c].fillna(0.0)
    return s


def impute(s):
    """expected contents of lost sessions from completed ones: N >= m, similar
    2005 count, reweighted for their own chance of having been lost"""
    done = (s.disposition == 'completed').values & (s.N.values > 0)
    Y = s[V].values.astype(float).copy()
    links = []
    lost = np.where((s.plost.values > 0.001) & (s.disposition != 'completed').values)[0]
    if not len(lost) or not done.any():
        return Y, links
    Nd, lxd = s.N.values[done], np.log1p(s.trees_2005.values[done])
    hd = s.h.values[done]
    w0 = np.minimum((1 - hd) ** (-Nd), 50)
    nd, bd = s.nta.values[done], s.borough.values[done]
    Yd = Y[done]
    comp, cb = {}, {}
    # composition of the sessions that are lost: long ones, in proportion to their risk
    wl = w0 * (1 - (1 - np.maximum(hd, 1e-4)) ** Nd)
    wl = wl / wl.mean()
    for b in np.unique(bd):
        q = bd == b
        cb[b] = (wl[q, None] * Yd[q]).sum(0) / (wl[q] * Nd[q]).sum()
    for a in np.unique(nd):
        q = nd == a
        b = bd[q][0]
        # composition per record; borough composition worth 20 records
        comp[a] = ((wl[q, None] * Yd[q]).sum(0) + OPT['shr'] * cb[b]) / ((wl[q] * Nd[q]).sum() + OPT['shr'])
    al = sum(cb.values()) / len(cb)
    lx, nta, bor = np.log1p(s.trees_2005.values), s.nta.values, s.borough.values
    m, h = s.m.values, s.h.values
    for i in lost:
        w = w0 * np.exp(-0.5 * ((lxd - lx[i]) / OPT['bw']) ** 2) + 1e-9
        w = w * np.where(nd == nta[i], OPT['own'], np.where(bd == bor[i], OPT['bor'], 1))
        if np.isnan(m[i]):
            w = w * (1 - (1 - h[i]) ** Nd)
        else:
            w = w * (Nd >= m[i])
        en = (w * Nd).sum() / w.sum() if w.sum() > 0 else m[i] * 1.1
        ci = comp.get(nta[i], cb.get(bor[i], al))
        Y[i] = en * ci
        links.append((i, en, ci, w * (Nd - en) / max(w.sum(), 1e-300)))
    return Y, (np.where(done)[0], Nd, Yd, wl, comp, links)


def features(x, b):
    x = np.asarray(x, float)
    X = [x == 0, np.minimum(x, 20.0)]
    for k in range(len(BOR)):
        X += [b == k, (b == k) * x]
    return np.column_stack(X).astype(float)


def estimate(f, s, t, D=None):
    D = {} if D is None else D
    s = prepare(f, s, t, D)
    D['sessions'] = sessions(s, D)
    A = f.groupby(['borough', 'nta'], sort=True).trees_2005.agg(X='sum', B='size').reset_index()
    A['sel'] = A.nta.isin(s.nta)
    fit = {}
    for b, g in A.groupby('borough'):
        fit[b] = [start_share(g[c].values, NSEL[b], g.sel.values) for c in 'XB']
    D['stage1'] = fit
    nx, nb = [sum(v[i] > 0 for v in fit.values()) for i in (0, 1)]
    size = 'B' if nb > nx else 'X'
    if nx == nb and nx:
        px, pb = [np.prod([max(v[i], 1e-9) for v in fit.values()]) for i in (0, 1)]
        size = 'B' if px < pb else 'X'     # probability of the selection itself
    D['size'] = size
    A['pi'] = 1.0
    for b, g in A.groupby('borough'):
        A.loc[g.index, 'pi'] = inclusion(g[size].values, max(NSEL[b], int(g.sel.sum())))

    Y, link = impute(s)
    done = (s.disposition == 'completed').values
    W = np.where(done, 1.0, s.plost.fillna(0).values)
    D['blocks'] = s.assign(W=W)
    code = {b: k for k, b in enumerate(BOR)}
    sb, fb = s.borough.map(code).values, f.borough.map(code).values
    aidx = {n: i for i, n in enumerate(A.nta)}
    Fi, Si = f.nta.map(aidx).values, s.nta.map(aidx).values
    pi, B = A.pi.values, A.B.values.astype(float)
    nw = np.bincount(Si, W, len(A))
    # working regression of block contents on the 2005 count
    w = W * (B / np.maximum(nw, 1) / pi)[Si]
    Xs, Xf = features(s.trees_2005, sb), features(f.trees_2005, fb)
    XtW = Xs.T * w
    beta = np.linalg.solve(XtW @ Xs + 1e-6 * np.eye(Xs.shape[1]) * w.mean(), XtW @ Y)
    Ps, Pf = Xs @ beta, Xf @ beta
    I = np.where(nw > 0)[0]
    nv = len(V)
    E = np.zeros((len(A), nv))
    RES = np.zeros_like(Y)
    LEV = np.zeros((len(A), nv))
    for j in range(nv):
        y, p, pf = Y[:, j], Ps[:, j], Pf[:, j]
        r = y - p
        rb = np.bincount(Si, W * r, len(A)) / np.maximum(nw, 1e-9)
        pb = np.bincount(Si, W * p, len(A)) / np.maximum(nw, 1e-9)
        pF = np.bincount(Fi, pf, len(A)) / B
        dp, dr = p - pb[Si], r - rb[Si]
        Sxx = np.bincount(Si, W * dp * dp, len(A))
        Sxy = np.bincount(Si, W * dp * dr, len(A))
        good = (nw > 10) & (Sxx > 1e-9)
        sl = np.where(good, Sxy / np.maximum(Sxx, 1e-9), 0)
        s2 = np.bincount(Si, W * (dr - sl[Si] * dp) ** 2, len(A)) / np.maximum(nw - 2, 1)
        v = s2 / np.maximum(Sxx, 1e-9)
        u = np.where(good, 1 / (v + 0.1), 0)
        tau2 = max(0.0, (u * (sl ** 2 - v)).sum() / max(u.sum(), 1e-12))
        sh = sl * tau2 / (tau2 + v + 1e-12)
        E[:, j] = B * (rb + sh * (pF - pb))
        LEV[:, j] = np.where(good, (pF - pb) ** 2 * nw / np.maximum(Sxx, 1e-9) * tau2 / (tau2 + v + 1e-12), 0)
        RES[:, j] = dr - sh[Si] * dp
    fitted = np.zeros((len(BOR), nv))
    np.add.at(fitted, fb, Pf)
    Ab = A.borough.map(code).values
    # expansion of the neighbourhood residuals
    T = fitted.copy()
    G = np.zeros(len(A))                         # expansion weight
    for b in range(len(BOR)):
        q = np.where((Ab == b) & (nw > 0))[0]
        if not len(q):
            continue
        # unsampled part: residual per block face, sampled ones by odds of omission
        o = (1 - pi[q]) / pi[q]
        uns = B[(Ab == b) & (nw == 0)].sum()
        den = (o * B[q]).sum()
        G[q] = 1 + (o * uns / den if den > 0 else 0)
        T[b] += (G[q, None] * E[q]).sum(0)
    ncomp = np.bincount(Si, done, len(A))

    XtWXi = np.linalg.inv(XtW @ Xs + 1e-6 * np.eye(Xs.shape[1]) * w.mean())
    # what of the 2005 distribution the sample itself does not match, per borough
    cal = np.zeros((len(BOR), Xs.shape[1]))
    np.add.at(cal, fb, Xf)
    np.add.at(cal, sb, -Xs * (W * (G * B / np.maximum(nw, 1))[Si])[:, None])
    RAW = Y - Ps

    gk = W * (B / np.maximum(nw, 1) * G)[Si]
    # influence of every completed block face on the imputed contents
    IMP = np.zeros_like(Y)
    if link:
        di, Nd, Yd, wl, comp, links = link
        need = {}
        for i, en, ci, u in links:
            IMP[di] += gk[i] * u[:, None] * ci
            need[Si[i]] = need.get(Si[i], 0) + gk[i] * en
        for a, amt in need.items():
            q = Si[di] == a
            ci = comp.get(A.nta[a])
            if ci is not None:
                IMP[di[q]] += amt * wl[q, None] * (Yd[q] - Nd[q, None] * ci) / ((wl[q] * Nd[q]).sum() + OPT['shr'])
    IMP = np.nan_to_num(IMP)

    def variance(c, bors):
        """variance of sum over bors of T.c"""
        v = 0.0
        e = E @ c
        r = RES @ c
        lev = LEV @ (c * c) / max((c * c).sum(), 1e-300)
        rr = np.bincount(Si, done * r * r, len(A)) / np.maximum(ncomp - 1, 1)
        rm = np.bincount(Si, done * r, len(A)) / np.maximum(ncomp, 1)
        rr = np.maximum(rr - rm ** 2, 0)
        v2 = B ** 2 * np.maximum(1 - ncomp / B, 0) / np.maximum(nw, 1) * rr * (1 + lev)
        parts = []
        for b in bors:
            q = np.where((Ab == b) & (nw > 0) & (pi < 1))[0]
            k = np.where((Ab == b) & (nw > 0))[0]
            vb = (G[k] * v2[k]).sum()
            if len(q) > 1:
                rate = e[q] / B[q]
                o = (1 - pi[q]) / pi[q]
                mean = (o * e[q]).sum() / max((o * B[q]).sum(), 1e-9)
                z = (G[q] - 1) * B[q] * (rate - mean)
                uns = B[(Ab == b) & (nw == 0)]
                ww = o * B[q] / (o * B[q]).sum()
                s2u = (ww * (rate - mean) ** 2).sum() * len(q) / (len(q) - 1)
                # error of the predicted part + spread of the unsampled ones
                v1 = (z ** 2).sum() * len(q) / (len(q) - 1) + s2u * (uns ** 2).sum()
                vb += v1
                parts.append((v1, len(q) - 1))
            v += vb
        df = v * v / max(sum(a * a / d for a, d in parts), 1e-300) if parts else 200
        # error of the imputed contents of lost sessions
        k = done & np.isin(sb, list(bors))
        a1, a2 = gk[k] * r[k], (IMP @ c)[k]
        v += max(0.0, (a2 * a2 + 2 * a1 * a2).sum())
        # error of the working regression, clustered by neighbourhood
        inf = (cal[list(bors)].sum(0) @ XtWXi) @ XtW * (RAW @ c)
        v += (np.bincount(Si, inf, len(A)) ** 2).sum() * len(I) / max(1, len(I) - Xs.shape[1])
        return v, max(4.0, min(df, 200.0))

    tot = T.sum(0)
    ix = {k: i for i, k in enumerate(V)}
    allb = range(len(BOR))
    L = tot[ix['live']]
    out = {}

    def put(name, est, c, bors, scale=1.0, extra=0.0):
        v, df = variance(c, bors)
        hw = OPT['widen'] * tdist.ppf(.975, df) * math.sqrt(v + extra)
        out[name] = [est * scale, (est - hw) * scale, (est + hw) * scale]
    one = np.eye(nv)
    for name, k in (('live_trees', 'live'), ('dead_and_stumps', 'dead'), ('large_trees', 'large'),
                    ('planetree_live', 'plane')):
        put(name, tot[ix[k]], one[ix[k]], allb)
    put('manhattan_live', T[0, ix['live']], one[ix['live']], [0])
    # second-phase (rating) variance not already in the between-block spread
    gb = (B / np.maximum(nw, 1) * G)[Si]
    ph2 = (gb ** 2 * s.poor2.values * (ncomp / B)[Si]).sum() / L ** 2
    for name, k, den, sc, ex in (('mean_dbh_in', 'dbh', 'valid', 1, 0), ('poor_condition_pct', 'poor', 'live', 100, ph2),
                                 ('oak_pct', 'oak', 'live', 100, 0)):
        R = tot[ix[k]] / tot[ix[den]]
        put(name, R, (one[ix[k]] - R * one[ix[den]]) / tot[ix[den]], allb, sc, ex)
    for k, (e, lo, hi) in out.items():
        e = max(e, 0.0)
        out[k] = [e, min(max(lo, 0.0), e), max(hi, e)]
    return out


def main():
    f, s, t = read(sys.argv[1])
    D = {}
    o = estimate(f, s, t, D)
    with open(sys.argv[2], 'w', encoding='utf-8') as g:
        g.write('quantity,estimate,ci_low,ci_high\n')
        for k in Q:
            g.write(k + ',' + ','.join('%.6f' % z for z in o[k]) + '\n')
    print('stage-1 size used:', D['size'], D['stage1'])
    print('duplicate rows', D['duplicate_rows'], '| units', D['units'], '| rating step', D['rating_step'],
          D['gaps_between_rated'], '| 18-60 in / rated', D['big_rated'])
    print('neighbourhoods with passed-over blocks', [k for k, v in D['sessions'].items() if v[2]])


if __name__ == '__main__':
    main()
