"""Estimates for the street-tree sample inventory.

The written protocol is used only where the files bear it out. The stage-1
draw is replayed from the frame to find the size measure that reproduces the
selected neighbourhoods. Repeat uploads of a block face are dropped. Block faces are not weighted by the
nominal stage-2 fraction: completed block faces are calibrated (raked) to the
frame's own block-face counts by neighbourhood, borough and 2005-count class, which
corrects both for block faces that were not drawn at random and for block
faces without an inventory. Diameters entered as circumference are detected
by neighbourhood and converted. Variances come from a stratified delete-one
jackknife that repeats the calibration in every replicate.
"""
import sys

import numpy as np
import pandas as pd
from scipy import stats

N_NTA = {"Manhattan": 16, "Bronx": 20, "Brooklyn": 28, "Queens": 32, "Staten Island": 12}
FINE_EDGES = [-1, 0, 1, 2, 3, 4, 6, 8, 10, 13, 16, 20, 30, 10**9]
COARSE_EDGES = [-1, 0, 4, 12, 10**9]
TOP_EDGES = [-1, 20, 25, 30, 40, 55, 80, 10**9]
MIN_FINE = 40      # completed block faces per borough x fine class
MIN_COARSE = 6     # completed block faces per neighbourhood x coarse class
MIN_TOP = 12       # completed block faces per citywide class of the densest block faces
RAKE_ROUNDS = 25
GIRTH_SHARE = 0.9  # share of entries on the circumference lattice that marks a neighbourhood
QUANTITIES = [
    "live_trees",
    "dead_and_stumps",
    "mean_dbh_in",
    "large_trees",
    "poor_condition_pct",
    "planetree_live",
    "manhattan_live",
    "oak_pct",
]
COLS = ["live", "gone", "dbh_sum", "dbh_n", "large", "plane", "oak", "rated", "poor", "manh"]


def _sizes(frame, measure):
    col = ("trees_2005", "sum") if measure == "trees_2005" else ("block_id", "size")
    return frame.groupby(["borough", "nta"]).agg(size=col, blocks=("block_id", "size")).reset_index()


def inclusion_probabilities(frame, measure="trees_2005"):
    """First-stage probability of every neighbourhood under a size measure."""
    psu = _sizes(frame, measure)
    psu["prob"] = np.nan
    for borough, n in N_NTA.items():
        rows = psu.index[psu.borough == borough]
        size = psu.loc[rows, "size"].astype(float)
        certain = pd.Series(False, index=rows)
        while True:
            k = n - certain.sum()
            cut = size[~certain].sum() / k
            new = (~certain) & (size >= cut)
            if not new.any():
                break
            certain |= new
        k = n - certain.sum()
        psu.loc[rows, "prob"] = np.where(certain, 1.0, k * size / size[~certain].sum())
    return psu


def replay_fits(frame, sample, measure):
    """Could the protocol's stage-1 draw with this size measure give this sample?

    The draw is deterministic up to one random start per borough: units taken
    outright must all be present, and the others must be hit by start + i x
    step in the cumulated list. The sample fits if such a start exists.
    """
    psu = inclusion_probabilities(frame, measure)
    chosen = set(sample.nta)
    for borough, n in N_NTA.items():
        sub = psu[psu.borough == borough].sort_values("nta")
        certain = sub[sub.prob >= 1.0]
        if not set(certain.nta) <= chosen:
            return False
        rest = sub[sub.prob < 1.0]
        k = n - len(certain)
        picked = rest.nta.isin(chosen).to_numpy()
        if picked.sum() != k:
            return False
        step = rest["size"].sum() / k
        upper = rest["size"].cumsum().to_numpy(float)
        lower = upper - rest["size"].to_numpy(float)
        i = np.arange(k)
        low = max(0.0, (lower[picked] - i * step).max())
        high = min(step, (upper[picked] - i * step).min())
        if not low < high:
            return False
    return True


def stage1(frame, sample):
    """Selection probabilities under the size measure that reproduces the sample."""
    fits = [m for m in ("trees_2005", "block_faces") if replay_fits(frame, sample, m)]
    measure = fits[0] if fits else "trees_2005"
    return inclusion_probabilities(frame, measure), measure, fits


def duplicate_uploads(trees):
    """Rows that are second uploads of a block face.

    Record identifiers form one run with a wide gap before a final group. If
    every record after the gap is an exact copy of a record of the same block
    face before it, the final group is a repeat upload.
    """
    ids = np.sort(trees.tree_id.to_numpy())
    gaps = np.diff(ids)
    if len(gaps) == 0:
        return np.zeros(len(trees), dtype=bool)
    j = int(gaps.argmax())
    cut = ids[j]
    late = (trees.tree_id > cut).to_numpy()
    if gaps[j] < 20 * np.median(gaps[gaps > 0]) or late.mean() > 0.3:
        return np.zeros(len(trees), dtype=bool)
    key = ["block_id", "status", "dbh_in", "species", "condition"]
    early = trees[~late].groupby(key).size().rename("n_early")
    later = trees[late].groupby(key).size().rename("n_late")
    both = pd.concat([early, later], axis=1).fillna(0)
    if (both.n_late > both.n_early).any():
        return np.zeros(len(trees), dtype=bool)
    return late


def girth_neighbourhoods(sample, trees):
    """Neighbourhoods whose diameter column holds circumference.

    A circumference in whole inches of a tree with a whole-inch diameter k is
    round(pi k): 3, 6, 9, 13, 16, 19, ... About a third of all integers are of
    that form, so ordinary diameters land on it about a third of the time and
    circumference entries always.
    """
    lattice = np.unique(np.floor(np.pi * np.arange(1, 400) + 0.5).astype(int))
    t = trees.merge(sample[["block_id", "nta"]], on="block_id")
    t = t[t.dbh_in > 0]
    share = t.dbh_in.isin(lattice).groupby(t.nta).mean()
    return set(share.index[share > GIRTH_SHARE]), share


def corrected_diameter(sample, trees):
    flagged, _ = girth_neighbourhoods(sample, trees)
    nta = trees.block_id.map(sample.set_index("block_id").nta)
    d = trees.dbh_in.to_numpy(float)
    return np.where(nta.isin(flagged), np.floor(d / np.pi + 0.5), d)


def block_table(frame, sample, trees):
    """One row per completed block face with its totals and frame attributes."""
    t = trees.copy()
    dbh = corrected_diameter(sample, t)
    live = (t.status == "Alive").to_numpy()
    valid = live & (dbh >= 1) & (dbh <= 60)
    species = t.species.fillna("")
    rated = live & t.condition.isin(["Good", "Fair", "Poor"]).to_numpy()
    phase2 = np.where(valid & (dbh >= 18), 1.0, 5.0)
    t = pd.DataFrame(
        {
            "block_id": t.block_id,
            "live": live.astype(float),
            "gone": (~live).astype(float),
            "dbh_sum": np.where(valid, dbh, 0.0),
            "dbh_n": valid.astype(float),
            "large": (valid & (dbh >= 24)).astype(float),
            "plane": (live & (species == "Platanus x acerifolia")).astype(float),
            "oak": (live & species.str.startswith("Quercus")).astype(float),
            "rated": np.where(rated, phase2, 0.0),
            "poor": np.where(rated & (t.condition == "Poor"), phase2, 0.0),
        }
    )
    sums = t.groupby("block_id").sum()
    blocks = sample[sample.disposition == "completed"].merge(frame[["block_id", "trees_2005"]], on="block_id", how="left")
    blocks = blocks.merge(sums, left_on="block_id", right_index=True, how="left").fillna({c: 0.0 for c in sums.columns})
    blocks["manh"] = np.where(blocks.borough == "Manhattan", blocks.live, 0.0)
    return blocks.reset_index(drop=True)


def merged_classes(cls_done, n_classes, minimum):
    """Map class -> group so that every group has at least `minimum` completed."""
    groups = [[c] for c in range(n_classes)]
    count = lambda g: int(np.isin(cls_done, g).sum())
    while len(groups) > 1 and min(count(g) for g in groups) < minimum:
        j = min(range(len(groups)), key=lambda i: count(groups[i]))
        k = j - 1 if j > 0 else 1
        groups[min(j, k)] = groups[min(j, k)] + groups[max(j, k)]
        del groups[max(j, k)]
    out = np.zeros(n_classes, dtype=int)
    for i, g in enumerate(groups):
        out[g] = i
    return out


def calibration(frame, blocks, psu):
    """Cells and frame targets for the two raking margins.

    Margin A: neighbourhood x coarse 2005-count class. Margin B: borough x
    fine 2005-count class. Margin C: citywide classes that split the densest
    block faces (over 20 trees in 2005) further, because few of them are
    completed and one open-ended class under-corrects. Targets are frame
    block-face counts of the selected
    neighbourhoods; they are returned per neighbourhood so that a jackknife
    replicate can reweight them.
    """
    ntas = list(pd.unique(blocks.nta))
    nta_id = {n: i for i, n in enumerate(ntas)}
    fr = frame[frame.nta.isin(ntas)]
    fr_nta = fr.nta.map(nta_id).to_numpy()
    bl_nta = blocks.nta.map(nta_id).to_numpy()
    boroughs = list(pd.unique(blocks.borough))
    boro_of_nta = np.array([boroughs.index(blocks.borough[bl_nta == i].iloc[0]) for i in range(len(ntas))])
    margins = []
    city_of_nta = np.zeros(len(ntas), dtype=int)
    for edges, minimum, level in ((COARSE_EDGES, MIN_COARSE, "nta"), (FINE_EDGES, MIN_FINE, "borough"), (TOP_EDGES, MIN_TOP, "city")):
        k = len(edges) - 1
        fr_cls = pd.cut(fr.trees_2005, edges, labels=False).to_numpy()
        bl_cls = pd.cut(blocks.trees_2005, edges, labels=False).to_numpy()
        owner_of_nta = {"nta": np.arange(len(ntas)), "borough": boro_of_nta, "city": city_of_nta}[level]
        owner_fr = owner_of_nta[fr_nta]
        owner_bl = owner_of_nta[bl_nta]
        n_owner = int(owner_of_nta.max()) + 1
        group = np.zeros((n_owner, k), dtype=int)
        for o in range(n_owner):
            group[o] = merged_classes(bl_cls[owner_bl == o], k, minimum)
        cell_fr = owner_fr * k + group[owner_fr, fr_cls]
        cell_bl = owner_bl * k + group[owner_bl, bl_cls]
        ncell = n_owner * k
        # frame block faces per (neighbourhood, cell)
        target = np.zeros((len(ntas), ncell))
        np.add.at(target, (fr_nta, cell_fr), 1.0)
        margins.append((cell_bl, target))
    prob = psu.set_index("nta").prob.reindex(ntas).to_numpy()
    size = psu.set_index("nta").blocks.reindex(ntas).to_numpy()
    return bl_nta, prob, size, margins


def point(w0, y, margins, nta_weight):
    """Rake starting weights to the frame targets and form the eight quantities."""
    w = w0.copy()
    targets = [nta_weight @ target for _, target in margins]
    for _ in range(RAKE_ROUNDS):
        for (cell, _), tgt in zip(margins, targets):
            have = np.bincount(cell, w, len(tgt))
            w = w * np.divide(tgt, have, out=np.zeros(len(tgt)), where=have > 0)[cell]
    live, gone, dbh_sum, dbh_n, large, plane, oak, rated, poor, manh = w @ y
    return np.array([live, gone, dbh_sum / dbh_n, large, 100 * poor / rated, plane, manh, 100 * oak / live])


def estimate(frame, sample, trees):
    psu, _, _ = stage1(frame, sample)
    trees = trees[~duplicate_uploads(trees)]
    blocks = block_table(frame, sample, trees)
    bl_nta, prob, size, margins = calibration(frame, blocks, psu)
    y = blocks[COLS].to_numpy(float)
    done_n = np.bincount(bl_nta, minlength=len(prob)).astype(float)
    nta_w = 1.0 / prob
    w0 = (nta_w * size / done_n)[bl_nta]
    theta = point(w0, y, margins, nta_w)

    # Jackknife. Neighbourhoods are the units inside a borough; a neighbourhood
    # taken outright is its own stratum with its block faces as units.
    certain = prob >= 1.0
    boro = blocks.borough.to_numpy()
    variance = np.zeros(len(theta))
    dof = 0
    for b in pd.unique(boro):
        units = np.unique(bl_nta[(boro == b) & ~certain[bl_nta]])
        n = len(units)
        if n < 2:
            continue
        dof += n - 1
        reps = np.empty((n, len(theta)))
        for i, u in enumerate(units):
            g = nta_w.copy()
            g[units] *= n / (n - 1.0)
            g[u] = 0.0
            reps[i] = point(w0 * (g / nta_w)[bl_nta], y, margins, g)
        variance += (n - 1.0) / n * ((reps - theta) ** 2).sum(axis=0)
    for u in np.flatnonzero(certain):
        rows = np.flatnonzero(bl_nta == u)
        n = len(rows)
        if n < 2:
            continue
        dof += n - 1
        reps = np.empty((n, len(theta)))
        for i, r in enumerate(rows):
            w = w0.copy()
            w[r] = 0.0
            reps[i] = point(w, y, margins, nta_w)
        variance += (1.0 - n / size[u]) * (n - 1.0) / n * ((reps - theta) ** 2).sum(axis=0)
    half = stats.t.ppf(0.975, dof) * np.sqrt(variance)
    return pd.DataFrame({"quantity": QUANTITIES, "estimate": theta, "ci_low": theta - half, "ci_high": theta + half})


def main(data_dir, out_path):
    frame = pd.read_csv(f"{data_dir}/frame_blocks.csv")
    sample = pd.read_csv(f"{data_dir}/sample_blocks.csv")
    trees = pd.read_csv(f"{data_dir}/trees.csv", keep_default_na=False)
    result = estimate(frame, sample, trees)
    result.to_csv(out_path, index=False, float_format="%.6f")
    print(result.to_string(index=False))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
