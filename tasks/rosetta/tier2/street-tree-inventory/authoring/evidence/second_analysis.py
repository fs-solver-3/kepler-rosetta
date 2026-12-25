#!/usr/bin/env python3
"""A second analysis of one season, built independently of solution/estimate.py.

Usage: python3 second_analysis.py SEASON_DIR OUT_CSV

It shares no code with the reference and makes a different choice at every step:
  diameter unit        likelihood of the rating pattern under each unit (reference: lattice share first)
  lost sessions        loss rate from the equation "weighted completed block faces = assigned block
                       faces" in offices that passed nothing over (reference: counts the holes)
  not drawn at random  post-stratification inside each neighbourhood (reference: raking on three margins)
  final calibration    linear (regression) calibration on borough, 2005 count and its square root
                       (reference: classes of the 2005 count)
  variance             rescaling bootstrap of neighbourhoods and, inside neighbourhoods taken with
                       certainty, of block faces (reference: delete-one jackknife)
It serves to show how far two sound analyses of the same season can differ.
"""
import sys

import numpy as np
import pandas as pd
from scipy import optimize, stats

N_NTA = {"Manhattan": 16, "Bronx": 20, "Brooklyn": 28, "Queens": 32, "Staten Island": 12}
QUANTITIES = ["live_trees", "dead_and_stumps", "mean_dbh_in", "large_trees", "poor_condition_pct",
              "planetree_live", "manhattan_live", "oak_pct"]
BOOT = 80
EPS = 1e-3


def first_stage(frame, chosen):
    """Inclusion probabilities under the size measure for which the draw is possible."""
    best = None
    for measure in ("trees", "faces"):
        probs, feasible = {}, 0
        for borough, n in N_NTA.items():
            sub = frame[frame.borough == borough]
            g = sub.groupby("nta").trees_2005
            size = (g.sum() if measure == "trees" else g.size()).sort_index().astype(float)
            sure = pd.Series(False, index=size.index)
            while (n - sure.sum()) > 0:
                add = ~sure & (size * (n - sure.sum()) >= size[~sure].sum())
                if not add.any():
                    break
                sure |= add
            k = int(n - sure.sum())
            pi = pd.Series(1.0, index=size.index)
            if k > 0:
                pi[~sure] = size[~sure] * k / size[~sure].sum()
            probs.update(pi.to_dict())
            picked = np.array([c in chosen for c in size.index])
            rest = ~sure.to_numpy()
            ok = picked[sure.to_numpy()].all() and picked[rest].sum() == k
            if ok and k > 0:
                hi = np.cumsum(pi.to_numpy()[rest])
                lo = hi - pi.to_numpy()[rest]
                s = picked[rest]
                j = np.arange(k)
                ok = min(1.0, (hi[s] - j).min()) > max(0.0, (lo[s] - j).max())
            feasible += bool(ok)
        if best is None or feasible > best[0]:
            best = (feasible, probs)
    return best[1]


def units_by_rating(nta, entry, live, rated):
    """Divisor per neighbourhood that makes the rating pattern most likely."""
    small = live & (entry >= 1) & (entry <= 5)           # small in every unit
    rate = rated[small].mean() if small.any() else 0.2
    rate = min(max(rate, 0.02), 0.6)
    k = np.arange(1, 500)
    lattice = {np.pi: np.floor(np.pi * k + 0.5), 2.54: np.floor(2.54 * k + 0.5)}
    out = {}
    for name in np.unique(nta):
        m = (nta == name)
        e, lv, rt = entry[m], live[m], rated[m]
        best, best_ll = 1.0, None
        for div in (1.0, np.pi, 2.54):
            if div != 1.0 and not np.isin(e[e > 0], lattice[div]).all():
                continue
            d = np.floor(e / div + 0.5)
            big = lv & (d >= 18) & (d <= 60)
            oth = lv & ~big
            ll = (np.where(rt[big], np.log(1 - EPS), np.log(EPS)).sum()
                  + np.where(rt[oth], np.log(rate), np.log(1 - rate)).sum())
            if best_ll is None or ll > best_ll + 1e-9:
                best, best_ll = div, ll
        out[name] = best
    return out


def main(season_dir, out_path):
    frame = pd.read_csv(f"{season_dir}/frame_blocks.csv")
    sample = pd.read_csv(f"{season_dir}/sample_blocks.csv")
    trees = pd.read_csv(f"{season_dir}/trees.csv", keep_default_na=False)
    trees = trees.drop_duplicates(["block_id", "tree_id"]).reset_index(drop=True)
    sample = sample.merge(frame[["block_id", "trees_2005"]], on="block_id").sort_values(["nta", "block_id"]).reset_index(drop=True)
    nta_names, nta_i = np.unique(sample.nta.to_numpy(), return_inverse=True)
    n_nta = len(nta_names)
    boroughs = list(N_NTA)
    boro_i = sample.borough.map({b: i for i, b in enumerate(boroughs)}).to_numpy()
    boro_of_nta = np.array([boro_i[nta_i == u][0] for u in range(n_nta)])
    done = (sample.disposition == "completed").to_numpy()
    x = sample.trees_2005.to_numpy(float)

    # tree records -> block totals
    t_nta = trees.block_id.map(sample.set_index("block_id").nta).to_numpy()
    entry = trees.dbh_in.to_numpy(float)
    live = (trees.status == "Alive").to_numpy()
    rated = trees.condition.isin(["Good", "Fair", "Poor"]).to_numpy() & live
    unit = units_by_rating(t_nta, entry, live, rated)
    d = np.floor(entry / np.array([unit[n] for n in t_nta]) + 0.5)
    valid = live & (d >= 1) & (d <= 60)
    big = valid & (d >= 18)
    oth = live & ~big
    step = oth.sum() / max((oth & rated).sum(), 1)
    rw = np.where(big, 1.0, step) * rated
    sp = trees.species.to_numpy()
    oak = np.array([s.startswith("Quercus") for s in sp])
    cols = np.column_stack([live, ~live, np.where(valid, d, 0.0), valid, valid & (d >= 24), live & (sp == "Platanus x acerifolia"),
                            live & oak, rw, rw * (trees.condition == "Poor").to_numpy(), np.ones(len(trees))]).astype(float)
    pos = pd.Series(np.arange(len(sample)), index=sample.block_id.to_numpy())
    tb = pos.reindex(trees.block_id).to_numpy()
    tot = np.zeros((len(sample), cols.shape[1]))
    np.add.at(tot, tb, cols)
    y = tot[:, -1]
    manh = np.where(boro_i == 0, tot[:, 0], 0.0)
    no = trees.tree_id.to_numpy() % 10000
    first = np.full(len(sample), np.nan)
    last = np.full(len(sample), np.nan)
    order = np.argsort(no, kind="stable")
    first[tb[order[::-1]]] = no[order[::-1]]
    last[tb[order]] = no[order]

    # offices that passed block faces over: a run of not-completed faces that used fewer numbers than it has faces
    skipper = np.zeros(n_nta, dtype=bool)
    for u in range(n_nta):
        rows = np.flatnonzero(nta_i == u)
        prev, pending = 0.0, 0
        for r in rows:
            if done[r] and np.isfinite(first[r]):
                if pending and first[r] - prev - 1 < pending:
                    skipper[u] = True
                prev, pending = last[r], 0
            elif not done[r]:
                pending += 1

    # first-stage and frame quantities
    pi1 = first_stage(frame, set(nta_names))
    prob = np.array([pi1[n] for n in nta_names], dtype=float)
    prob = np.where(prob > 0, prob, 1.0)
    fr = frame[frame.nta.isin(set(nta_names))]
    fr_nta = np.searchsorted(nta_names, fr.nta.to_numpy())
    big_n = np.bincount(fr_nta, minlength=n_nta).astype(float)
    n_as = np.bincount(nta_i, minlength=n_nta).astype(float)
    edges = np.array([0.5, 3.5, 9.5])
    cls_fr, cls_as = np.searchsorted(edges, fr.trees_2005.to_numpy()), np.searchsorted(edges, x)
    group = np.zeros((n_nta, 4), dtype=int)
    for u in range(n_nta):                               # merge classes until each has 8 assigned faces
        cnt = np.bincount(cls_as[nta_i == u], minlength=4)
        g, acc = 0, 0
        for c in range(4):
            group[u, c] = g
            acc += cnt[c]
            if acc >= 8 and cnt[c + 1:].sum() >= 8:
                g, acc = g + 1, 0
    cell_as = nta_i * 4 + group[nta_i, cls_as]
    cell_total = np.bincount(fr_nta * 4 + group[fr_nta, cls_fr], minlength=n_nta * 4).astype(float)
    sk_edges = np.array([0.5, 4.5, 9.5, 14.5, 19.5])
    sk_cls = np.searchsorted(sk_edges, x)

    def aux(xv, b):
        z = np.zeros((len(xv), 12))
        z[np.arange(len(xv)), b] = 1.0
        z[np.arange(len(xv)), 5 + b] = np.minimum(xv, 40.0)
        z[:, 10] = np.sqrt(xv)
        z[:, 11] = xv == 0
        return z

    z_done = aux(x[done], boro_i[done])
    z_total = aux(frame.trees_2005.to_numpy(float), frame.borough.map({b: i for i, b in enumerate(boroughs)}).to_numpy()).sum(axis=0)
    in_sk = skipper[nta_i]
    clean_as = ~in_sk
    yd = y[done]

    def point(mult):
        """mult: bootstrap multiplier of every assigned block face."""
        a = mult * (big_n / n_as / prob)[nta_i]
        have = np.bincount(cell_as, a, n_nta * 4)
        scale = (np.bincount(nta_i, a, n_nta) / np.maximum(big_n, 1))[np.arange(n_nta * 4) // 4]     # replicate's expansion of the office
        a = a * np.divide(cell_total * scale, have, out=np.ones(len(have)), where=have > 0)[cell_as]
        ad = a[done]
        target = a[clean_as].sum()
        cd = clean_as[done]
        f = lambda q: (ad[cd] * (1 - q) ** (-yd[cd])).sum() - target
        q = 0.0 if f(0.0) >= 0 else optimize.brentq(f, 0.0, 0.3)
        w = ad * (1 - q) ** (-yd)
        if in_sk.any():
            need = np.bincount(sk_cls[in_sk], a[in_sk], 6)
            sd = in_sk[done]
            got = np.bincount(sk_cls[done][sd], w[sd], 6)
            for c in range(5, 0, -1):                    # pool sparse upper classes downwards
                if np.bincount(sk_cls[done][sd], minlength=6)[c] < 20:
                    need[c - 1] += need[c]; got[c - 1] += got[c]; need[c] = got[c] = -1
            fac = np.ones(6)
            last_ok = 1.0
            for c in range(6):
                if got[c] > 0:
                    last_ok = need[c] / got[c]
                fac[c] = last_ok
            w = np.where(sd, w * fac[sk_cls[done]], w)
        zw = z_done * w[:, None]
        lam = np.linalg.lstsq(z_done.T @ zw, z_total - zw.sum(axis=0), rcond=None)[0]
        w = w * (1.0 + z_done @ lam)
        t = w @ tot[done][:, :9]
        return np.array([t[0], t[1], t[2] / t[3], t[4], 100 * t[8] / t[7], t[5], w @ manh[done], 100 * t[6] / t[0]])

    theta = point(np.ones(len(sample)))
    rng = np.random.default_rng(20151231)
    certain = prob >= 1.0
    reps = np.empty((BOOT, len(theta)))
    for b in range(BOOT):
        mult = np.ones(len(sample))
        for h in range(len(boroughs)):
            units = np.flatnonzero((boro_of_nta == h) & ~certain)
            n = len(units)
            if n >= 2:
                m = np.bincount(rng.integers(0, n, n - 1), minlength=n) * n / (n - 1.0)
                g = np.ones(n_nta)
                g[units] = m
                sel = np.isin(nta_i, units)
                mult[sel] = g[nta_i[sel]]
        for u in np.flatnonzero(certain):
            rows = np.flatnonzero(nta_i == u)
            n = len(rows)
            if n >= 2:
                m = np.bincount(rng.integers(0, n, n - 1), minlength=n) * n / (n - 1.0)
                mult[rows] = 1.0 + np.sqrt(max(0.0, 1.0 - n / big_n[u])) * (m - 1.0)
        reps[b] = point(mult)
    se = np.sqrt(((reps - theta) ** 2).mean(axis=0))
    n_free = np.array([((boro_of_nta == h) & ~certain).sum() for h in range(len(boroughs))])
    dof = np.full(len(theta), max(4, int((n_free - 1).clip(min=0).sum())))
    dof[6] = max(4, int(n_free[0] - 1))    # manhattan_live rests on the Manhattan neighbourhoods only
    rel = stats.t.ppf(0.975, dof) * se / theta
    res = pd.DataFrame({"quantity": QUANTITIES, "estimate": theta, "ci_low": theta * np.exp(-rel), "ci_high": theta * np.exp(rel)})
    res.to_csv(out_path, index=False, float_format="%.6f")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
