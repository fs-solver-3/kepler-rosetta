"""Street-tree inventory estimator. Usage: python3 estimate.py SEASON_DIR OUT_CSV   (see METHODS.md)"""
import os
import sys
import numpy as np
import pandas as pd
from scipy.optimize import nnls
from scipy.stats import t as tdist

N_SEL = {'Manhattan': 16, 'Bronx': 20, 'Brooklyn': 28, 'Queens': 32, 'Staten Island': 12}
UNITS = {'inch': 1.0, 'circumference': np.pi, 'cm': 2.54}
Y = ['N', 'live', 'dead', 'valid', 'dbh', 'large', 'poor', 'plane', 'oak']
C1, C2 = 0.4, 0.15                   # interval allowance, set by simulation
NCOL = [0, 1]                        # columns 'N' and 'live'
QUANT = ['live_trees', 'dead_and_stumps', 'mean_dbh_in', 'large_trees', 'poor_condition_pct',
         'planetree_live', 'manhattan_live', 'oak_pct']


# ---------------------------------------------------------------- stage 1
def pps_setup(size, n):
    """Protocol rule: list of certainties, remaining sizes (nta order), number left."""
    rem, cert = size.sort_index().astype(float), []
    while len(cert) < n and len(rem):
        q = rem[rem >= rem.sum() / (n - len(cert))]
        if not len(q):
            break
        cert += list(q.index)
        rem = rem.drop(q.index)
    return cert, rem, n - len(cert)


def feasibility(size, chosen):
    """Share of random starts that give exactly the observed set (0 = impossible), and
    the inclusion probabilities implied by this size measure."""
    n = len(chosen)
    cert, rem, m = pps_setup(size, n)
    pi = pd.Series(1.0, index=size.index)
    if m > 0 and len(rem):
        step = rem.sum() / m
        pi[rem.index] = (rem / step).clip(1e-6, 1)
    if not set(cert) <= chosen:
        return 0.0, pi
    sel = [i for i, k in enumerate(rem.index) if k in chosen]
    if len(sel) != m:
        return 0.0, pi
    if m == 0:
        return 1.0, pi
    hi = rem.cumsum().values
    lo = hi - rem.values
    a = max(lo[i] - j * step for j, i in enumerate(sel))
    b = min(hi[i] - j * step for j, i in enumerate(sel))
    return max(0.0, min(b, step) - max(a, 0.0)) / step, pi


def stage1(frame, sample, info):
    out, score = {}, {}
    for name in ('trees_2005', 'block_count'):
        pis, sc, nf = [], 0.0, 0
        for b, g in frame.groupby('borough'):
            gg = g.groupby('nta').trees_2005
            size = gg.sum() if name == 'trees_2005' else gg.size()
            ch = set(sample.nta[sample.borough == b])
            if not ch:
                continue
            w, pi = feasibility(size, ch)
            nf += w > 0
            sc += np.log(max(w, 1e-9))
            pis.append(pi)
        out[name], score[name] = pd.concat(pis), sc
        info['stage1_' + name] = '%d boroughs reproducible, log-score %.1f' % (nf, sc)
    best = 'block_count' if score['block_count'] > score['trees_2005'] else 'trees_2005'
    info['size_measure'] = best
    return out[best]


# ---------------------------------------------------------------- tree records
def fix_units(live, info):
    """Unit of each neighbourhood from the rating rule: every live tree of 18-60 in is
    rated, the others at 1/k, so the wrong unit leaves unrated 'large' trees."""
    e = live.dbh_in.values.astype(float)
    rated = live.rated.values
    small = e < 18
    r = np.clip(rated[small].mean() if small.any() else 0.2, 0.05, 0.5)
    ntas, code = np.unique(live.nta.values, return_inverse=True)
    ll, mlog = [], []
    for u in UNITS.values():
        d = np.rint(e / u)
        big = (d >= 18) & (d <= 60)
        p = np.where(big, 0.995, r)
        ll.append(np.bincount(code, np.log(np.where(rated, p, 1 - p)), len(ntas)))
        ok = (e > 0) & (d <= 60)
        lg = np.log(np.maximum(e / u, 0.5))
        mlog.append(np.bincount(code, lg * ok, len(ntas)) / np.maximum(np.bincount(code, ok, len(ntas)), 1))
    ll, mlog = np.array(ll), np.array(mlog)
    # whole-inch diameters turned into another unit fall on few whole numbers only
    for a, u in enumerate(UNITS.values()):
        hit = np.rint(np.rint(e / u) * u) == e
        share = np.bincount(code, hit, len(ntas)) / np.bincount(code, minlength=len(ntas))
        ll[a] += 20.0 * ((share > 0.97) & (u > 1))
    first = ll.argmax(0)
    mu = np.median(mlog[first, np.arange(len(ntas))])
    ll = ll - (mlog - mu) ** 2 / (2 * 0.35 ** 2)
    best = ll.argmax(0)
    names = np.array(list(UNITS))
    unit = dict(zip(ntas, names[best]))
    info['units'] = {k: v for k, v in unit.items() if v != 'inch'}
    s = np.sort(ll, 0)
    info['min_unit_margin'] = float((s[-1] - s[-2]).min())
    return np.where(best[code] == 0, e, np.rint(e / np.array(list(UNITS.values()))[best[code]]))


def rating_weights(live, info):
    """Weight 1 for the 18-60 in class; in the systematic list each rated tree stands for
    the trees around it (half the distance to the rated trees on either side)."""
    big = live.d.between(18, 60).values
    w = np.where(big & live.rated.values, 1.0, 0.0)
    oth = np.flatnonzero(~big)
    pos = np.flatnonzero(live.rated.values[oth])
    if len(pos):
        dif = np.diff(pos)
        k = int(np.median(dif)) if len(dif) else 5
        info['rating_step'] = k
        info['rating_step_share'] = float((dif == k).mean()) if len(dif) else 0.0
        if len(dif) and (dif == k).mean() > 0.9:
            ww = np.full(len(pos), len(oth) / len(pos))
        else:
            edge = np.r_[-0.5, (pos[1:] + pos[:-1]) / 2.0, len(oth) - 0.5]
            ww = np.diff(edge)
        w[oth[pos]] = ww
    nb = (big & ~live.rated.values).sum()
    info['unrated_18_60'] = int(nb)
    if nb and big.any():   # not foreseen by the protocol: spread over the rated ones
        w[big] *= big.sum() / max((big & live.rated.values).sum(), 1)
    return w


# ---------------------------------------------------------------- sessions
def classify_missing(s, info):
    """kind: C completed, L lost session, P passed over. gap: records known to have been
    opened in a lost session (NaN when the gap cannot be seen)."""
    kind = np.where(s.done, 'C', '?').astype(object)
    gap = np.full(len(s), np.nan)
    pos = np.arange(len(s))
    po = {}
    for h, idx in s.groupby('nta', sort=False).indices.items():
        idx = pos[idx]
        prev, run, slots = 0, [], []
        for i in idx:
            if not s.done.values[i]:
                run.append(i)
            elif s.N.values[i] > 0:
                if run:
                    slots.append((run, s.lo.values[i] - prev - 1))
                    run = []
                prev = s.hi.values[i]
        nogap = [r for r, g in slots if g <= 0]
        single = [g > 0 for r, g in slots if len(r) == 1]
        passing = len(nogap) > 0
        q = (sum(single) + 0.5) / (len(single) + 1.0) if passing else 1.0
        if run:
            slots.append((run, None))
        for r, g in slots:
            if g is not None and g <= 0:
                kind[r] = 'P'
                continue
            nl = len(r)
            if passing:
                nl = int(np.floor(q * len(r) + 0.5)) if g is None else 1 + int(np.floor(q * (len(r) - 1) + 0.5))
            r = sorted(r, key=lambda i: s.x.values[i])
            for j, i in enumerate(r):
                kind[i] = 'L' if j < nl else 'P'
                if j < nl and g is not None:
                    gap[i] = max(1, int(round(g / nl)))
        if passing:
            po[h] = int((kind[idx] == 'P').sum())
    s['kind'], s['gap'] = kind, gap
    info['passed_over'] = po
    info['lost_sessions'] = int((kind == 'L').sum())


def loss_rate(s, info):
    """Per-record freeze probability by neighbourhood, gamma-Poisson shrinkage."""
    L = s.kind.eq('L').groupby(s.nta).sum().astype(float)
    if L.sum() == 0:
        return pd.Series(0.0, index=L.index)
    E = s.N.where(s.kind == 'C', 0).groupby(s.nta).sum() + s.gap.fillna(s.gap.mean()).where(s.kind == 'L', 0).groupby(s.nta).sum()
    p = L.sum() / E.sum()
    info['freeze_per_record'] = float(p)
    ex = ((L - p * E) ** 2 - p * E).sum() / (E ** 2).sum()      # between-nta variance of the rate
    if ex <= 1e-10:
        return pd.Series(p, index=L.index)
    a = p * p / ex
    return ((L + a) / (E + a / p)).clip(0, 0.3)


# ---------------------------------------------------------------- model of a block's count
def basis(x):
    x = np.asarray(x, float)
    return np.column_stack([np.ones_like(x), x == 0, x > 0, np.minimum(x, 8), np.minimum(x, 20), np.minimum(x, 60)])


def shape(x, y, w, xu):
    """Non-negative, piecewise linear mean curve of y in the 2005 count."""
    r = np.sqrt(w / np.maximum(1.0 + x, 1))
    base = max(np.average(y, weights=w), 1e-9)
    try:
        c, _ = nnls(basis(x) * r[:, None], y * r)
    except RuntimeError:                         # no convergence: a flat curve
        c = np.r_[base, np.zeros(5)]
    return np.maximum(basis(x) @ c, 0.02 * base), np.maximum(basis(xu) @ c, 0.02 * base)


def impute_N(s, p):
    """E[N | x, at least gap records] for lost sessions; donors = completed blocks,
    reweighted for their chance of surviving, near in x and in the same borough."""
    c = s[s.kind == 'C']
    lost = np.flatnonzero(s.kind == 'L')
    N = s.N.values.astype(float).copy()
    if not len(lost):
        return N
    dn, dx = c.N.values.astype(float), np.log1p(c.x.values)
    pc = c.nta.map(p).values
    w0 = (1 - pc) ** (-dn)
    bor, nta = c.borough.values, c.nta.values
    for i in lost:
        x, g = np.log1p(s.x.values[i]), s.gap.values[i]
        same = (bor == s.borough.values[i]) * 1.0
        k = w0 * np.exp(-0.5 * ((dx - x) / 0.35) ** 2) * (0.15 + 0.85 * same) * (1 + 3 * (nta == s.nta.values[i]))
        if np.isnan(g):
            k = k * (1 - (1 - np.maximum(pc, 1e-4)) ** dn)
            g = 1
        k = k * (dn >= g)
        t = k.sum()
        N[i] = (k @ dn) / t if t > 1e-3 else max(g * 1.3, 1)
    return N


def balance(xs, xu):
    """Weights (mean 1) that make the visited blocks of one neighbourhood agree with all its
    blocks on the share of blocks with a 2005 count of 0 and the mean log count: an
    exponential tilt, close to 1 after a random draw, active after a biased one."""
    def z(x):
        return np.column_stack([x == 0, np.log1p(x)]).astype(float)
    Zs, tgt = z(xs), z(xu).mean(0)
    mu, sd = tgt, z(xu).std(0) + 1e-6
    Zs = (Zs - mu) / sd
    m0 = Zs.mean(0)
    chi = len(xs) * m0 @ np.linalg.solve(np.corrcoef(z(xu).T + 1e-9 * np.arange(len(xu))) + 0.02 * np.eye(2), m0)
    if not chi > 2:
        return np.ones(len(xs))
    aim = (2 / chi) * m0                      # leave the part that chance would explain
    lam, w = np.zeros(2), np.ones(len(xs))
    for _ in range(30):
        w = np.exp(np.clip(Zs @ lam, -1.7, 1.7))
        w /= w.sum()
        m = w @ Zs
        H = (Zs * w[:, None]).T @ Zs - np.outer(m, m) + 0.02 * np.eye(2)
        step = np.linalg.solve(H, -(m - aim + 0.002 * lam))
        lam = np.clip(lam + np.clip(step, -0.5, 0.5), -3, 3)
        if np.abs(step).max() < 1e-5:
            break
    return w * len(xs)


# ---------------------------------------------------------------- estimation
def analyse(season):
    info = {}
    frame = pd.read_csv(os.path.join(season, 'frame_blocks.csv'), dtype={'nta': str})
    sample = pd.read_csv(os.path.join(season, 'sample_blocks.csv'), dtype={'nta': str})
    trees = pd.read_csv(os.path.join(season, 'trees.csv'), dtype={'tree_id': str}, keep_default_na=False)
    frame = frame.drop_duplicates('block_id')
    sample = sample.drop_duplicates('block_id')
    fx = frame.set_index('block_id').trees_2005
    pi = stage1(frame, sample, info)

    n0 = len(trees)
    dup = trees.duplicated(['block_id', 'tree_id'])
    info['duplicate_rows'] = int(dup.sum())
    info['blocks_uploaded_twice'] = int(trees.block_id[dup].nunique())
    trees = trees[~dup].copy()
    trees['tree_id'] = trees.tree_id.str.zfill(7)
    trees['run'] = trees.tree_id.str[-4:].astype(int)
    trees = trees.sort_values(['block_id', 'tree_id'], kind='stable')

    s = sample.sort_values(['nta', 'block_id']).reset_index(drop=True)
    s['x'] = s.block_id.map(fx).fillna(0).astype(float)
    s['done'] = s.disposition.eq('completed').values
    ag = trees.groupby('block_id').run.agg(['size', 'min', 'max'])
    s['N'] = s.block_id.map(ag['size']).fillna(0)
    s['lo'] = s.block_id.map(ag['min']).fillna(0)
    s['hi'] = s.block_id.map(ag['max']).fillna(0)
    trees = trees.merge(s[['block_id', 'nta']], on='block_id')

    live = trees[trees.status == 'Alive'].copy()
    live['dbh_in'] = pd.to_numeric(live.dbh_in, errors='coerce').fillna(0)
    live['rated'] = live.condition.isin(['Good', 'Fair', 'Poor'])
    live['d'] = fix_units(live, info)
    live['rw'] = rating_weights(live, info)
    ok = live.d.between(1, 60)
    info['diameter_errors'] = int((~ok).sum())
    live['live'] = 1.0
    live['valid'] = ok * 1.0
    live['dbh'] = live.d.where(ok, 0.0)
    live['large'] = live.d.between(24, 60) * 1.0
    live['poor'] = live.rw * (live.condition == 'Poor')
    live['plane'] = (live.species.str.strip() == 'Platanus x acerifolia') * 1.0
    live['oak'] = live.species.str.strip().str.startswith('Quercus') * 1.0
    cols = [c for c in Y if c not in ('N', 'dead')]
    s = s.merge(live.groupby('block_id')[cols].sum(), left_on='block_id', right_index=True, how='left')
    s[cols] = s[cols].fillna(0.0)
    s['dead'] = s.N - s.live

    classify_missing(s, info)
    p = loss_rate(s, info)
    Nimp = impute_N(s, p)
    v = (s.kind != 'P').values
    s = s[v].reset_index(drop=True)
    s['Nimp'] = Nimp[v]
    s['done'] = s.kind == 'C'

    F = frame[['borough', 'nta', 'trees_2005']].rename(columns={'trees_2005': 'x'})
    Mh = F.groupby('nta').size()
    nh = s.groupby('nta').size()
    s['w'] = (s.nta.map(Mh) / s.nta.map(nh) / s.nta.map(pi)).values
    fg = {h: g.values for h, g in F.groupby('nta').x}
    s['bal'] = 1.0
    for h, ii in s.groupby('nta').indices.items():
        s.loc[ii, 'bal'] = balance(s.x.values[ii], fg[h])
    s['w'] *= s.bal
    share_passed = float(1 - v.mean())
    tilt = float((s.bal ** 2).mean() - 1)
    info['share_passed'], info['tilt'] = share_passed, tilt
    # allowance for what the linearised variance leaves out (METHODS.md, calibration)
    widen = min(1.02 + C1 * share_passed + C2 * tilt, 1.5)
    s['excess'] = np.minimum((1 - s.nta.map(p)).values ** (-s.N.values.astype(float)) - 1, 3.0) + 1e-9
    ntas = np.array(sorted(s.nta.unique()))
    hb = s.groupby('nta').borough.first()[ntas].values
    PI = pi[ntas].values
    J = len(Y)
    T, TV = np.zeros(J), np.zeros((J, J))
    comp = []
    man = None
    for b in N_SEL:
        S = s[s.borough == b]
        U = F[F.borough == b]
        if not len(S):
            continue
        hs = ntas[hb == b]
        pih = PI[hb == b]
        H = len(hs)
        sc = pd.Index(hs).get_indexer(S.nta)
        uc = pd.Index(hs).get_indexer(U.nta)
        inn = uc >= 0
        done = S.done.values
        xs, xu, w, bal = S.x.values, U.x.values, S.w.values, S.bal.values
        Yo = S[Y].values.astype(float).copy()
        Yo[:, 0] = S.Nimp.values
        # composition of lost blocks: completed blocks weighted by their odds of having been
        # lost, whose totals estimate those of the lost blocks without bias
        nd = Yo[:, 0] * done
        lw = S.excess.values * done
        if not done.all():
            wl = lw[done]
            _, alln = shape(xs[done], nd[done], wl, xs)
            for j in range(1, J):
                _, all_ = shape(xs[done], Yo[done, j], wl, xs)
                rat = all_ / alln
                num = np.bincount(sc, Yo[:, j] * lw, H)
                den = np.bincount(sc, rat * nd * lw, H)
                pool = num.sum() / max(den.sum(), 1e-9)
                k0 = 0.05 * den.mean()
                c = (num + k0 * pool) / (den + k0)
                Yo[~done, j] = (Yo[:, 0] * rat * c[sc])[~done]
        # neighbourhood totals (ratio to the curve), borough totals (ratio to the curve)
        A, Ah, Th = np.zeros(J), np.zeros((H, J)), np.zeros((H, J))
        D = np.zeros_like(Yo)
        for j in range(J):
            ms, mu = shape(xs, Yo[:, j], w, xu)
            Ah[:, j] = np.bincount(uc[inn], mu[inn], H)
            A[j] = mu.sum()
            bm = np.bincount(sc, bal * ms, H)
            c = np.bincount(sc, bal * Yo[:, j], H) / bm
            Th[:, j] = c * Ah[:, j]
            D[:, j] = bal * (Yo[:, j] - c[sc] * ms) * (Ah[:, j] / bm)[sc]
        R = (Th / pih[:, None]).sum(0) / (Ah / pih[:, None]).sum(0)
        Tb = R * A
        g = A / (Ah / pih[:, None]).sum(0)
        e = (Th - R * Ah) * g
        # variance pieces as lists of covariance matrices with their df
        nc = pih < 0.999999
        V1 = np.zeros((J, J))
        m = nc.sum()
        if m > 1:
            z = e[nc] / pih[nc][:, None]
            ww = 1 - pih[nc]
            z = z - (ww[:, None] * z).sum(0) / ww.sum()
            V1 = (z * ww[:, None]).T @ z * m / max(m - 2, 1)
        comp.append((b, V1, max(m - 1, 1)))
        V2 = np.zeros((J, J))
        M = Mh[hs].values
        for h in range(H):
            q = (sc == h) & done
            k = q.sum()
            if k < 2:
                continue
            # a completed block also speaks for lost ones like it: influence W*d with
            # W = 1/P(session survives); the finite population factor applies to the draw only
            W = 1 + S.excess.values[q]
            W = np.repeat(W[:, None], J, 1)
            W[:, NCOL] = 1 + 0.4 * (W[:, NCOL] - 1)    # sizes borrow from all neighbourhoods
            f2 = np.full((len(W), J), min((sc == h).sum() / M[h], 1.0))
            f2[:, Y.index('poor')] = 0.0
            dd = D[q] * np.sqrt(np.maximum(W ** 2 - f2 * W, 0))
            V2 += dd.T @ dd * k / (k - 1) * (g[:, None] @ g[None, :]) / pih[h]
        comp.append((b, V2, max(done.sum() - H, 1)))
        T += Tb
        if b == 'Manhattan':
            man = Tb[Y.index('live')]
    ix = {k: i for i, k in enumerate(Y)}

    def ci(est, grad, only=None, lo=0.0, hi=np.inf):
        vs = [(grad @ V @ grad, df) for b, V, df in comp if only is None or b == only]
        tot = sum(a for a, _ in vs)
        df = tot ** 2 / max(sum(a * a / d for a, d in vs), 1e-300) if tot > 0 else 30
        h = widen * tdist.ppf(0.975, max(df, 3)) * np.sqrt(max(tot, 0))
        if est > 0 and lo == 0:                      # log scale, right-skewed estimates
            r = h / est
            return est, est * np.exp(-r), min(est * np.exp(r), hi)
        return est, max(est - h, lo), min(est + h, hi)

    def unit(k, f=1.0):
        a = np.zeros(J)
        a[ix[k]] = f
        return a

    def ratio(a, b, f):
        r = T[ix[a]] / T[ix[b]]
        return f * r, f * (unit(a) - r * unit(b)) / T[ix[b]]

    res = {'live_trees': ci(T[ix['live']], unit('live')),
           'dead_and_stumps': ci(T[ix['dead']], unit('dead')),
           'mean_dbh_in': ci(*ratio('dbh', 'valid', 1.0)),
           'large_trees': ci(T[ix['large']], unit('large')),
           'poor_condition_pct': ci(*ratio('poor', 'live', 100.0), hi=100.0),
           'planetree_live': ci(T[ix['plane']], unit('plane')),
           'manhattan_live': ci(man, unit('live'), only='Manhattan'),
           'oak_pct': ci(*ratio('oak', 'live', 100.0), hi=100.0)}
    return res, info


def write(res, path):
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write('quantity,estimate,ci_low,ci_high\n')
        for q in QUANT:
            e, a, b = [float(v) for v in res[q]]
            fh.write('%s,%.6f,%.6f,%.6f\n' % (q, e, min(a, e), max(b, e)))


if __name__ == '__main__':
    result, details = analyse(sys.argv[1])
    write(result, sys.argv[2])
    for key, val in details.items():
        print(key, val)
