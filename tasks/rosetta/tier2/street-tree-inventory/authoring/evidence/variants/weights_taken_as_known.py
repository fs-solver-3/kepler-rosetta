#!/usr/bin/env python3
"""Estimates for one season of the street-tree sample inventory.

Usage: python3 estimate.py SEASON_DIR OUT_CSV

Every recorded departure is looked for in the season's files and acted on only if found.
  stage-1 size measure   the systematic draw is replayed under both size measures
  repeat uploads         exact repeats of a record (same identifier) are dropped
  diameter unit          per neighbourhood: every entry on the circumference or centimetre lattice,
                         confirmed by the rating rule (no unrated tree of 18 to 60 in after conversion)
  rating step            inverse of the observed rating rate among the other live trees
  block faces not drawn at random
                         assigned block faces are raked to the frame by 2005-count class
  lost sessions          loss rate per opened record from the holes in the running numbers; a
                         completed block face with y records is weighted by (1 - q)^-y
  block faces passed over
                         offices with not-completed block faces that used no running numbers;
                         completed block faces there are adjusted by 2005-count class
Completed block faces are finally calibrated to the known number of block faces of the whole
population by borough and 2005-count class. Variances come from a jackknife that deletes one
neighbourhood at a time within a borough, and one group of block faces at a time within a
neighbourhood taken with certainty, and repeats every weighting step in every replicate.
Intervals are set on the log scale with Satterthwaite degrees of freedom.
"""
import sys

import numpy as np
import pandas as pd
from scipy import stats

N_NTA = {"Manhattan": 16, "Bronx": 20, "Brooklyn": 28, "Queens": 32, "Staten Island": 12}
QUANTITIES = ["live_trees", "dead_and_stumps", "mean_dbh_in", "large_trees", "poor_condition_pct",
              "planetree_live", "manhattan_live", "oak_pct"]
COLS = ["live", "gone", "dbh_sum", "dbh_n", "large", "plane", "oak", "rated", "poor", "manh"]
FINE_EDGES = [-1, 0, 1, 2, 3, 4, 6, 8, 10, 13, 16, 20, 30, 10**9]
COARSE_EDGES = [-1, 0, 4, 12, 10**9]
TOP_EDGES = [-1, 20, 25, 30, 40, 55, 80, 10**9]
MIN_FINE, MIN_COARSE, MIN_TOP, MIN_SKIP = 40, 6, 12, 25
RAKE_ROUNDS = 20
LATTICE_SHARE = 0.97
GROUPS = 6


# ---------------------------------------------------------------- stage 1
def stage1_probabilities(frame, measure):
    col = ("trees_2005", "sum") if measure == "trees_2005" else ("block_id", "size")
    psu = frame.groupby(["borough", "nta"]).agg(size=col, blocks=("block_id", "size")).reset_index()
    psu["prob"] = np.nan
    for borough, n in N_NTA.items():
        rows = psu.index[psu.borough == borough]
        size = psu.loc[rows, "size"].astype(float)
        certain = pd.Series(False, index=rows)
        while True:
            k = n - certain.sum()
            if k <= 0:
                break
            new = (~certain) & (size >= size[~certain].sum() / k)
            if not new.any():
                break
            certain |= new
        k = n - certain.sum()
        rest = size[~certain].sum()
        psu.loc[rows, "prob"] = np.where(certain, 1.0, k * size / rest if rest > 0 else 0.0)
    return psu


def replay_fits(psu, chosen):
    """Number of boroughs in which a random start reproduces the selected neighbourhoods."""
    fits = 0
    for borough, n in N_NTA.items():
        sub = psu[psu.borough == borough].sort_values("nta")
        certain = sub[sub.prob >= 1.0]
        rest = sub[sub.prob < 1.0]
        k = n - len(certain)
        picked = rest.nta.isin(chosen).to_numpy()
        if not set(certain.nta) <= chosen or picked.sum() != k:
            continue
        if k == 0:
            fits += 1
            continue
        step = rest["size"].sum() / k
        upper = rest["size"].cumsum().to_numpy(float)
        lower = upper - rest["size"].to_numpy(float)
        i = np.arange(k)
        if max(0.0, (lower[picked] - i * step).max()) < min(step, (upper[picked] - i * step).min()):
            fits += 1
    return fits


def stage1(frame, sample):
    chosen = set(sample.nta)
    best = None
    for measure in ("trees_2005", "block_faces"):
        psu = stage1_probabilities(frame, measure)
        score = replay_fits(psu, chosen)
        if best is None or score > best[0]:
            best = (score, psu, measure)
    return best[1], best[2]


# ---------------------------------------------------------------- records
def diameter_units(sample, trees):
    """Divisor of the diameter entries of each neighbourhood: 1, pi or 2.54."""
    k = np.arange(1, 500)
    lattice = {np.pi: set(np.floor(np.pi * k + 0.5).astype(int)), 2.54: set(np.floor(2.54 * k + 0.5).astype(int))}
    nta = trees.block_id.map(sample.set_index("block_id").nta)
    live = (trees.status == "Alive").to_numpy()
    rated = trees.condition.isin(["Good", "Fair", "Poor"]).to_numpy()
    entry = trees.dbh_in.to_numpy(float)
    out = {}
    for name, idx in pd.Series(np.arange(len(trees))).groupby(nta.to_numpy()).groups.items():
        idx = np.asarray(idx)
        e = entry[idx]
        pos = e > 0
        best, best_key = 1.0, None
        for div in (1.0, np.pi, 2.54):
            if div != 1.0:
                if pos.sum() < 12 or np.isin(e[pos], list(lattice[div])).mean() < LATTICE_SHARE:
                    continue
            d = np.floor(e / div + 0.5)
            clash = int((live[idx] & (d >= 18) & (d <= 60) & ~rated[idx]).sum())   # must be rated, is not
            key = (clash, 0 if div != 1.0 else 1)
            if best_key is None or key < best_key:
                best, best_key = div, key
        out[name] = best
    return out


def block_table(frame, sample, trees):
    """Completed block faces with their totals; repeat uploads dropped, diameters converted."""
    t = trees.drop_duplicates().copy()
    unit = diameter_units(sample, t)
    div = t.block_id.map(sample.set_index("block_id").nta).map(unit).to_numpy(float)
    dbh = np.floor(t.dbh_in.to_numpy(float) / div + 0.5)
    live = (t.status == "Alive").to_numpy()
    valid = live & (dbh >= 1) & (dbh <= 60)
    big = valid & (dbh >= 18)
    rated = live & t.condition.isin(["Good", "Fair", "Poor"]).to_numpy()
    other = live & ~big
    step = other.sum() / max((other & rated).sum(), 1)
    phase2 = np.where(big, 1.0, step)
    species = t.species.fillna("")
    cols = pd.DataFrame(
        {
            "block_id": t.block_id.to_numpy(),
            "records": 1.0,
            "live": live.astype(float),
            "gone": (~live).astype(float),
            "dbh_sum": np.where(valid, dbh, 0.0),
            "dbh_n": valid.astype(float),
            "large": (valid & (dbh >= 24)).astype(float),
            "plane": (live & (species == "Platanus x acerifolia").to_numpy()).astype(float),
            "oak": (live & species.str.startswith("Quercus").to_numpy()).astype(float),
            "rated": np.where(rated, phase2, 0.0),
            "poor": np.where(rated & (t.condition == "Poor").to_numpy(), phase2, 0.0),
        }
    )
    sums = cols.groupby("block_id").sum()
    no = t.assign(no=t.tree_id.to_numpy() % 10000).groupby("block_id").no.agg(["min", "max"])
    return sums, no


def session_evidence(assigned, no):
    """Runs of not-completed block faces between completed ones, in handheld order."""
    runs = []       # (neighbourhood index, number of block faces, hole size or -1 for a trailing run)
    order = np.lexsort((assigned.block_id.to_numpy(), assigned.nta_i.to_numpy()))
    done = assigned.done.to_numpy()
    nta_i = assigned.nta_i.to_numpy()
    first = assigned.block_id.map(no["min"]).to_numpy()
    last = assigned.block_id.map(no["max"]).to_numpy()
    cur, prev_last, pending = -1, 0, 0
    for j in order:
        if nta_i[j] != cur:
            if pending:
                runs.append((cur, pending, -1))
            cur, prev_last, pending = nta_i[j], 0, 0
        if done[j] and np.isfinite(first[j]):
            if pending:
                runs.append((cur, pending, int(first[j] - prev_last - 1)))
            prev_last, pending = last[j], 0
        elif not done[j]:
            pending += 1
    if pending:
        runs.append((cur, pending, -1))
    return np.array(runs, dtype=float).reshape(-1, 3)


# ---------------------------------------------------------------- weighting
def merged_classes(cls, n_classes, minimum):
    groups = [[c] for c in range(n_classes)]
    count = lambda g: int(np.isin(cls, g).sum())
    while len(groups) > 1 and min(count(g) for g in groups) < minimum:
        j = min(range(len(groups)), key=lambda i: count(groups[i]))
        k = j - 1 if j > 0 else 1
        groups[min(j, k)] = groups[min(j, k)] + groups[max(j, k)]
        del groups[max(j, k)]
    out = np.zeros(n_classes, dtype=int)
    for i, g in enumerate(groups):
        out[g] = i
    return out


def margin(frame_nta, frame_x, unit_nta, unit_x, owner_of_nta, edges, minimum, n_nta):
    """Cells of the units and frame block-face counts per (neighbourhood, cell)."""
    k = len(edges) - 1
    fr_cls = pd.cut(frame_x, edges, labels=False).to_numpy()
    un_cls = pd.cut(unit_x, edges, labels=False).to_numpy()
    owner_fr, owner_un = owner_of_nta[frame_nta], owner_of_nta[unit_nta]
    n_owner = int(owner_of_nta.max()) + 1
    group = np.zeros((n_owner, k), dtype=int)
    for o in range(n_owner):
        group[o] = merged_classes(un_cls[owner_un == o], k, minimum)
    cell_fr = owner_fr * k + group[owner_fr, fr_cls]
    cell_un = owner_un * k + group[owner_un, un_cls]
    target = np.zeros((n_nta, n_owner * k))
    np.add.at(target, (frame_nta, cell_fr), 1.0)
    return cell_un, target


def rake(w, margins, nta_weight):
    targets = [nta_weight @ target for _, target in margins]
    for _ in range(RAKE_ROUNDS):
        for (cell, _), tgt in zip(margins, targets):
            have = np.bincount(cell, w, len(tgt))
            w = w * np.divide(tgt, have, out=np.ones(len(tgt)), where=have > 0)[cell]
    return w


def estimate(frame, sample, trees):
    psu, measure = stage1(frame, sample)
    sums, no = block_table(frame, sample, trees)
    assigned = sample.merge(frame[["block_id", "trees_2005"]], on="block_id", how="left").reset_index(drop=True)
    ntas = list(pd.unique(assigned.nta))
    nta_id = {n: i for i, n in enumerate(ntas)}
    assigned["nta_i"] = assigned.nta.map(nta_id)
    assigned["done"] = (assigned.disposition == "completed").to_numpy()
    as_nta = assigned.nta_i.to_numpy()
    n_nta = len(ntas)
    boroughs = list(N_NTA)
    boro_of_nta = np.array([boroughs.index(assigned.borough[as_nta == i].iloc[0]) for i in range(n_nta)])
    prob = psu.set_index("nta").prob.reindex(ntas).to_numpy(float)
    prob = np.where(prob > 0, prob, 1.0)
    size = psu.set_index("nta").blocks.reindex(ntas).to_numpy(float)
    fr = frame[frame.nta.isin(ntas)]
    fr_nta = fr.nta.map(nta_id).to_numpy()
    x_as = assigned.trees_2005
    idx = np.flatnonzero(assigned.done.to_numpy())
    bl_nta = as_nta[idx]
    blocks = assigned.iloc[idx]
    tot = sums.reindex(blocks.block_id).fillna(0.0)
    ycount = tot.records.to_numpy(float)
    y = np.column_stack([tot[c].to_numpy(float) for c in COLS[:-1]] +
                        [np.where(blocks.borough.to_numpy() == "Manhattan", tot.live.to_numpy(float), 0.0)])

    # cells: assigned block faces against the frame, completed block faces against the frame
    own = {"nta": np.arange(n_nta), "borough": boro_of_nta, "city": np.zeros(n_nta, dtype=int)}
    as_margins = [margin(fr_nta, fr.trees_2005, as_nta, x_as, own[lvl], edges, mn, n_nta)
                  for edges, mn, lvl in ((COARSE_EDGES, MIN_COARSE, "nta"), (FINE_EDGES, MIN_FINE, "borough"), (TOP_EDGES, MIN_TOP, "city"))]
    boro_all = frame.borough.map({b: i for i, b in enumerate(boroughs)}).to_numpy()
    k_fine = len(FINE_EDGES) - 1
    cls_all = pd.cut(frame.trees_2005, FINE_EDGES, labels=False).to_numpy()
    cls_done = pd.cut(blocks.trees_2005, FINE_EDGES, labels=False).to_numpy()
    boro_done = boro_of_nta[bl_nta]
    grp = np.zeros((len(boroughs), k_fine), dtype=int)
    for b in range(len(boroughs)):
        grp[b] = merged_classes(cls_done[boro_done == b], k_fine, MIN_FINE)
    known_cell = boro_done * k_fine + grp[boro_done, cls_done]
    known_total = np.bincount(boro_all * k_fine + grp[boro_all, cls_all], minlength=len(boroughs) * k_fine).astype(float)
    n_as = np.bincount(as_nta, minlength=n_nta).astype(float)
    nta_w = 1.0 / prob
    base = (nta_w * size / n_as)[as_nta]

    # sessions: holes, lost sessions and offices that passed block faces over
    runs = session_evidence(assigned, no)
    r_nta = runs[:, 0].astype(int)
    interior = runs[:, 2] >= 0
    skipper = np.zeros(n_nta, dtype=bool)
    skipper[np.unique(r_nta[interior & (runs[:, 2] < runs[:, 1])])] = True
    lost_int = np.bincount(r_nta[interior], runs[interior, 1], n_nta)
    hole = np.bincount(r_nta[interior], runs[interior, 2], n_nta)
    lost_trail = np.bincount(r_nta[~interior], runs[~interior, 1], n_nta)
    records = np.bincount(bl_nta, ycount, n_nta)
    fine_as = pd.cut(x_as, FINE_EDGES, labels=False).to_numpy()
    sk_as = skipper[as_nta]
    sk_group = merged_classes(fine_as[idx][skipper[bl_nta]], len(FINE_EDGES) - 1, MIN_SKIP) if skipper.any() else None

    def weights(g, keep):
        """g: multiplier of each neighbourhood's first-stage weight; keep: 0/1 per assigned block face."""
        a = rake(g[as_nta] * base * keep, as_margins, g * nta_w)
        clean = g * ~skipper
        li, lt = (clean * lost_int).sum(), (clean * lost_trail).sum()
        if li > 0:
            q = (li + lt) / ((clean * records).sum() + (clean * hole).sum() * (li + lt) / li)
        else:
            q = 0.0
        w = a[idx] * (1.0 - q) ** (-ycount)
        if sk_group is not None:
            cls_as = sk_group[fine_as]
            need = np.bincount(cls_as[sk_as], a[sk_as], sk_group.max() + 1)
            in_sk = skipper[bl_nta]
            have = np.bincount(cls_as[idx][in_sk], w[in_sk], sk_group.max() + 1)
            factor = np.divide(need, have, out=np.ones(len(need)), where=have > 0)
            w = np.where(in_sk, w * factor[cls_as[idx]], w)
        have = np.bincount(known_cell, w, len(known_total))
        w = w * np.divide(known_total, have, out=np.ones(len(have)), where=have > 0)[known_cell]
        return w, q

    def point(g, keep):
        w, q = weights(g, keep)
        live, gone, dbh_sum, dbh_n, large, plane, oak, rated, poor, manh = w @ y
        return np.array([live, gone, dbh_sum / dbh_n, large, 100 * poor / rated, plane, manh, 100 * oak / live]), q

    ones, all_in = np.ones(n_nta), np.ones(len(assigned))
    theta, q_hat = point(ones, all_in)
    w_final = weights(ones, all_in)[0]

    def fixed(g, keep):
        w = w_final * g[bl_nta] * keep[idx]
        live, gone, dbh_sum, dbh_n, large, plane, oak, rated, poor, manh = w @ y
        return np.array([live, gone, dbh_sum / dbh_n, large, 100 * poor / rated, plane, manh, 100 * oak / live])
    certain = prob >= 1.0
    parts = []          # (variance contribution per quantity, degrees of freedom) of each stratum
    for b in range(len(boroughs)):
        units = np.flatnonzero((boro_of_nta == b) & ~certain)
        n = len(units)
        if n < 2:
            continue
        reps = np.empty((n, len(theta)))
        for i, u in enumerate(units):
            g = ones.copy()
            g[units] *= n / (n - 1.0)
            g[u] = 0.0
            reps[i] = fixed(g, all_in)
        parts.append(((n - 1.0) / n * ((reps - theta) ** 2).sum(axis=0), n - 1))
    rng = np.random.default_rng(12345)
    for u in np.flatnonzero(certain):
        rows = np.flatnonzero(as_nta == u)
        n = len(rows)
        if n < 2 * GROUPS:
            continue
        label = rng.permutation(n) % GROUPS
        reps = np.empty((GROUPS, len(theta)))
        for gi in range(GROUPS):
            keep = all_in.copy()
            keep[rows[label == gi]] = 0.0
            keep[rows[label != gi]] = GROUPS / (GROUPS - 1.0)
            reps[gi] = fixed(ones, keep)
        parts.append(((1.0 - n / size[u]) * (GROUPS - 1.0) / GROUPS * ((reps - theta) ** 2).sum(axis=0), GROUPS - 1))
    v = np.array([p[0] for p in parts])
    d = np.array([p[1] for p in parts], dtype=float)
    variance = v.sum(axis=0)
    # Satterthwaite degrees of freedom: a quantity carried by few strata gets few
    dof = np.where(variance > 0, variance ** 2 / np.maximum((v ** 2 / d[:, None]).sum(axis=0), 1e-300), 1.0)
    rel = stats.t.ppf(0.975, np.maximum(dof, 1.0)) * np.sqrt(variance) / theta
    # intervals on the log scale: every quantity is positive and its estimator is right-skewed
    res = pd.DataFrame({"quantity": QUANTITIES, "estimate": theta, "ci_low": theta * np.exp(-rel), "ci_high": theta * np.exp(rel)})
    res.attrs.update(q=q_hat, measure=measure, skippers=int(skipper.sum()))
    return res


def main(season_dir, out_path):
    frame = pd.read_csv(f"{season_dir}/frame_blocks.csv")
    sample = pd.read_csv(f"{season_dir}/sample_blocks.csv")
    trees = pd.read_csv(f"{season_dir}/trees.csv", keep_default_na=False)
    result = estimate(frame, sample, trees)
    result.to_csv(out_path, index=False, float_format="%.6f")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
