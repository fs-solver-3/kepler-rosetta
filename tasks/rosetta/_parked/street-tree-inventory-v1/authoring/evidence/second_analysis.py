"""A second analysis, differing from the reference in the steps that matter.

(1) Circumference neighbourhoods are found from the rating rule, not from the
values themselves: where live trees entered as 18 to 56 are mostly unrated,
the entries cannot be diameters. (2) Completed block faces are calibrated to
the frame by neighbourhood x coarse class and borough x fine class, and the
densest block faces are handled by exponential tilting so that the weighted
total of the 2005 counts equals the frame total, instead of by extra classes.
(3) Intervals use the jackknife standard error with normal quantiles.
(4) The stage-1 size measure is chosen by likelihood, not by replaying the
draw: a measure under which a neighbourhood that must be taken is absent has
likelihood zero; otherwise the selected set is scored with the selection
probabilities as independent. (5) Repeat uploads are found block face by
block face (two identical halves in identifier order); the smallest identifier
among those second halves marks where the repeat uploads begin. A few copies
of one- to three-tree block faces uploaded before the first such block face
can be missed; that is a handful of trees.
"""
import numpy as np
import pandas as pd

import analyze

CAP = 80.0
SCALE = 20.0


def girth_by_rating_rule(sample, trees):
    t = trees.merge(sample[["block_id", "nta"]], on="block_id")
    band = t[(t.status == "Alive") & t.dbh_in.between(18, 56)]
    rated = band.condition.isin(["Good", "Fair", "Poor"]).groupby(band.nta).mean()
    return set(rated.index[rated < 0.6])


def stage1_by_likelihood(frame, sample):
    chosen = set(sample.nta)
    best, best_ll = None, -np.inf
    for measure in ("trees_2005", "block_faces"):
        psu = analyze.inclusion_probabilities(frame, measure)
        took = psu.nta.isin(chosen).to_numpy()
        p = psu.prob.to_numpy()
        if (took[p >= 1.0] == 0).any():
            continue
        q = np.clip(p[p < 1.0], 1e-9, 1 - 1e-9)
        ll = np.where(took[p < 1.0], np.log(q), np.log(1 - q)).sum()
        if ll > best_ll:
            best, best_ll = psu, ll
    return best if best is not None else analyze.inclusion_probabilities(frame)


def repeat_uploads(trees):
    key = ["status", "dbh_in", "species", "condition"]
    starts = []
    for _, g in trees.sort_values(["block_id", "tree_id"]).groupby("block_id"):
        n = len(g)
        if n >= 4 and n % 2 == 0:
            a, b = g.iloc[: n // 2], g.iloc[n // 2:]
            if (a[key].to_numpy() == b[key].to_numpy()).all():
                starts.append((b.tree_id.min(), a.tree_id.max()))
    if len(starts) < 5:
        return np.zeros(len(trees), dtype=bool)
    # A few block faces have two identical halves by chance (four alike trees);
    # their second halves lie inside the ordinary identifier range. Repeat
    # uploads lie beyond every first half.
    ceiling = max(m for _, m in starts)
    beyond = [s for s, _ in starts if s > ceiling]
    if len(beyond) < 5:
        return np.zeros(len(trees), dtype=bool)
    return (trees.tree_id >= min(beyond)).to_numpy()


def tilted(w0, y, margins, nta_w, x, x_total_by_nta):
    w = w0.copy()
    targets = [nta_w @ t for _, t in margins]
    goal = nta_w @ x_total_by_nta

    def rake(w):
        for (cell, _), tgt in zip(margins, targets):
            have = np.bincount(cell, w, len(tgt))
            w = w * np.divide(tgt, have, out=np.zeros(len(tgt)), where=have > 0)[cell]
        return w

    for _ in range(12):
        w = rake(w)
        lam = 0.0
        for _ in range(8):
            e = np.exp(lam * x / SCALE)
            lam -= ((w * e * x).sum() - goal) / (w * e * x * x / SCALE).sum()
        w = w * np.exp(lam * x / SCALE)
    w = rake(w)
    live, gone, dbh_sum, dbh_n, large, plane, oak, rated, poor, manh = w @ y
    return np.array([live, gone, dbh_sum / dbh_n, large, 100 * poor / rated, plane, manh, 100 * oak / live])


def estimate(frame, sample, trees):
    trees = trees[~repeat_uploads(trees)]
    flagged = girth_by_rating_rule(sample, trees)
    nta = trees.block_id.map(sample.set_index("block_id").nta)
    t = trees.copy()
    t["dbh_in"] = np.where(nta.isin(flagged), np.floor(t.dbh_in / np.pi + 0.5), t.dbh_in).astype(int)
    original = analyze.corrected_diameter
    analyze.corrected_diameter = lambda s, tr: tr.dbh_in.to_numpy(float)
    try:
        blocks = analyze.block_table(frame, sample, t)
    finally:
        analyze.corrected_diameter = original
    psu = stage1_by_likelihood(frame, sample)
    bl_nta, prob, size, margins = analyze.calibration(frame, blocks, psu)
    margins = margins[:2]
    ntas = list(pd.unique(blocks.nta))
    fr = frame[frame.nta.isin(ntas)]
    x_by_nta = np.minimum(fr.trees_2005, CAP).groupby(fr.nta).sum().reindex(ntas).to_numpy(float)
    x = np.minimum(blocks.trees_2005.to_numpy(float), CAP)
    y = blocks[analyze.COLS].to_numpy(float)
    done_n = np.bincount(bl_nta, minlength=len(prob)).astype(float)
    nta_w = 1.0 / prob
    w0 = (nta_w * size / done_n)[bl_nta]
    theta = tilted(w0, y, margins, nta_w, x, x_by_nta)
    certain = prob >= 1.0
    boro = blocks.borough.to_numpy()
    variance = np.zeros(len(theta))
    for b in pd.unique(boro):
        units = np.unique(bl_nta[(boro == b) & ~certain[bl_nta]])
        n = len(units)
        if n < 2:
            continue
        reps = np.empty((n, len(theta)))
        for i, u in enumerate(units):
            g = nta_w.copy()
            g[units] *= n / (n - 1.0)
            g[u] = 0.0
            reps[i] = tilted(w0 * (g / nta_w)[bl_nta], y, margins, g, x, x_by_nta)
        variance += (n - 1.0) / n * ((reps - theta) ** 2).sum(axis=0)
    # block faces inside neighbourhoods taken outright: grouped jackknife, ten groups each
    for u in np.flatnonzero(certain):
        rows = np.flatnonzero(bl_nta == u)
        groups = np.array_split(rows, min(10, len(rows)))
        n = len(groups)
        if n < 2:
            continue
        reps = np.empty((n, len(theta)))
        for i, grp in enumerate(groups):
            w = w0.copy()
            w[grp] = 0.0
            reps[i] = tilted(w, y, margins, nta_w, x, x_by_nta)
        variance += (1.0 - len(rows) / size[u]) * (n - 1.0) / n * ((reps - theta) ** 2).sum(axis=0)
    half = 1.959964 * np.sqrt(variance)
    return pd.DataFrame({"quantity": analyze.QUANTITIES, "estimate": theta, "ci_low": theta - half, "ci_high": theta + half})
