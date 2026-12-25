"""Analyses that leave out one step, used to check that the limits reject them."""
import numpy as np
import pandas as pd

import analyze

_CALIBRATION = analyze.calibration


def _with(patches, frame, sample, trees):
    saved = {k: getattr(analyze, k) for k in patches}
    for k, v in patches.items():
        setattr(analyze, k, v)
    try:
        return analyze.estimate(frame, sample, trees)
    finally:
        for k, v in saved.items():
            setattr(analyze, k, v)


def _assigned_calibration(frame, blocks, psu, sample, fine):
    """Protocol taken at its word: targets are the assigned block faces scaled by
    the nominal stage-2 fraction, so only completion is adjusted for."""
    bl_nta, prob, size, margins = _CALIBRATION(frame, blocks, psu)
    ntas = list(pd.unique(blocks.nta))
    asg = sample.merge(frame[["block_id", "trees_2005"]], on="block_id")
    nta_id = {n: i for i, n in enumerate(ntas)}
    a_nta = asg.nta.map(nta_id).to_numpy()
    n_asg = np.bincount(a_nta, minlength=len(ntas))
    out = []
    if fine:
        cell_bl, target = margins[1]
        k = len(analyze.FINE_EDGES) - 1
        boroughs = list(pd.unique(blocks.borough))
        a_cls = pd.cut(asg.trees_2005, analyze.FINE_EDGES, labels=False).to_numpy()
        b_cls = pd.cut(blocks.trees_2005, analyze.FINE_EDGES, labels=False).to_numpy()
        lookup = {}
        for c, cl, b in zip(cell_bl, b_cls, blocks.borough):
            lookup[(boroughs.index(b), cl)] = c
        cell_a = np.array([lookup.get((boroughs.index(b), cl), -1) for b, cl in zip(asg.borough, a_cls)])
        # classes without a completed block face fall back to the nearest listed class
        for i in np.flatnonzero(cell_a < 0):
            b = boroughs.index(asg.borough.iloc[i])
            near = min((abs(cl - a_cls[i]), c) for (bb, cl), c in lookup.items() if bb == b)[1]
            cell_a[i] = near
        t = np.zeros_like(target)
        np.add.at(t, (a_nta, cell_a), (size / n_asg)[a_nta])
        out.append((cell_bl, t))
    cell = bl_nta
    t = np.zeros((len(ntas), len(ntas)))
    t[np.arange(len(ntas)), np.arange(len(ntas))] = size
    out.append((cell, t))
    return bl_nta, prob, size, out


def nominal_design(frame, sample, trees):
    """Stage-2 fraction from the protocol; completion adjusted by 2005-count class."""
    return _with({"calibration": lambda f, b, p: _assigned_calibration(f, b, p, sample, True)}, frame, sample, trees)


def within_nta(frame, sample, trees):
    """Completed block faces stand in for all block faces of their neighbourhood."""
    return _with({"calibration": lambda f, b, p: _assigned_calibration(f, b, p, sample, False)}, frame, sample, trees)


def no_unit_fix(frame, sample, trees):
    """Reference weights, diameters used as entered."""
    return _with({"corrected_diameter": lambda s, t: t.dbh_in.to_numpy(float)}, frame, sample, trees)


def protocol_stage1(frame, sample, trees):
    """Reference analysis with the size measure the protocol names."""
    return _with({"stage1": lambda f, smp: (analyze.inclusion_probabilities(f, "trees_2005"), "trees_2005", [])}, frame, sample, trees)


def keep_duplicates(frame, sample, trees):
    """Reference analysis without removing repeat uploads."""
    return _with({"duplicate_uploads": lambda t: np.zeros(len(t), dtype=bool)}, frame, sample, trees)


def unweighted_rating(frame, sample, trees):
    """Reference analysis, but every rated tree counts once."""
    original = analyze.block_table

    def table(frame_, sample_, trees_):
        blocks = original(frame_, sample_, trees_)
        trees_ = trees_.reset_index(drop=True)
        live = trees_.status == "Alive"
        rated = live & trees_.condition.isin(["Good", "Fair", "Poor"])
        t = pd.DataFrame({"block_id": trees_.block_id, "rated": rated.astype(float),
                          "poor": (rated & (trees_.condition == "Poor")).astype(float)})
        sums = t.groupby("block_id").sum()
        for c in ("rated", "poor"):
            blocks[c] = blocks.block_id.map(sums[c]).fillna(0.0)
        return blocks

    return _with({"block_table": table}, frame, sample, trees)


def expansion(frame, sample, trees):
    """Frame block faces over completed block faces times the sample totals, with
    independent-draw intervals; diameters as entered."""
    done = sample[sample.disposition == "completed"]
    live = trees.status == "Alive"
    valid = live & trees.dbh_in.between(1, 60)
    rated = live & trees.condition.isin(["Good", "Fair", "Poor"])
    species = trees.species.fillna("")
    manhattan = trees.block_id.isin(done.block_id[done.borough == "Manhattan"])

    def total(flag):
        y = flag.groupby(trees.block_id).sum().reindex(done.block_id, fill_value=0).to_numpy(float)
        est = len(frame) * y.mean()
        half = 1.96 * len(frame) * y.std(ddof=1) / np.sqrt(len(y))
        return est, est - half, est + half

    def mean(values):
        values = np.asarray(values, float)
        est = values.mean()
        half = 1.96 * values.std(ddof=1) / np.sqrt(len(values))
        return est, est - half, est + half

    rows = [total(live), total(~live), mean(trees.dbh_in[valid]), total(valid & (trees.dbh_in >= 24)),
            mean(100.0 * (trees.condition[rated] == "Poor")), total(live & (species == "Platanus x acerifolia")),
            total(live & manhattan), mean(100.0 * species[live].str.startswith("Quercus"))]
    out = pd.DataFrame(rows, columns=["estimate", "ci_low", "ci_high"])
    out.insert(0, "quantity", analyze.QUANTITIES)
    return out
