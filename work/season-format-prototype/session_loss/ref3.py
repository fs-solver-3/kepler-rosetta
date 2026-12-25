"""Reference analysis, second cut, for the session-loss prototype.

Weights are built in two separate steps:
  1. every ASSIGNED block face (completed or not) is weighted to the frame: first-stage weight,
     neighbourhood expansion, then raking to the frame's block-face counts by 2005-count class
     (this needs only the 2005 count, known for every assigned block face, and corrects block
     faces that were not drawn at random);
  2. a completed block face with y records is multiplied by (1-q)^-y, the inverse of the chance
     that a session of y records survives.
The loss rate q comes from the holes in the handhelds' running numbers (mode "holes"), or, without
that evidence, from the equation sum over completed of a_i (1-q)^-y_i = sum over assigned of a_i
(mode "plain").
"""
import os
import sys

import numpy as np
import pandas as pd
from scipy import optimize, stats

TASK = "/home/desktopuser/Work/kepler-rosetta/tasks/rosetta/tier2/street-tree-inventory"
sys.path.insert(0, os.path.join(TASK, "solution"))
import analyze as A  # noqa: E402

QUANTITIES = A.QUANTITIES
COLS = A.COLS
RAKE_ROUNDS = 25


def dedup(trees, mode):
    if mode == "holes":
        return trees.drop_duplicates()
    return trees[~A.duplicate_uploads(trees)]


def hole_counts(sample, trees):
    """Per neighbourhood: records of completed sessions, interior hole total, interior and trailing lost sessions."""
    t = trees.assign(no=trees.tree_id % 10000)
    g = t.groupby("block_id").no
    first_no, last_no, n_rec = g.min(), g.max(), g.size()
    out = {}
    for nta, s in sample.sort_values("block_id").groupby("nta"):
        done = s[s.disposition == "completed"]
        if done.empty:
            out[nta] = (0.0, 0.0, 0.0, float(len(s)))
            continue
        last_block = done.block_id.max()
        opened = float(last_no.reindex(done.block_id).max())
        records = float(n_rec.reindex(done.block_id).sum())
        lost_int = float(((s.disposition != "completed") & (s.block_id < last_block)).sum())
        lost_trail = float(((s.disposition != "completed") & (s.block_id > last_block)).sum())
        out[nta] = (records, opened - records, lost_int, lost_trail)
    return out


def rake(w, margins, targets):
    for _ in range(RAKE_ROUNDS):
        for (cell, _), tgt in zip(margins, targets):
            have = np.bincount(cell, w, len(tgt))
            w = w * np.divide(tgt, have, out=np.zeros(len(tgt)), where=have > 0)[cell]
    return w


def estimate(frame, sample, trees, mode="holes", variance_too=True):
    psu, _, _ = A.stage1(frame, sample)
    trees = dedup(trees, mode)
    blocks = A.block_table(frame, sample, trees)                      # completed block faces
    n_rec = trees.groupby("block_id").size()
    blocks["y"] = blocks.block_id.map(n_rec).fillna(0).to_numpy()
    assigned = sample.merge(frame[["block_id", "trees_2005"]], on="block_id", how="left").reset_index(drop=True)
    as_nta, prob, size, margins = A.calibration(frame, assigned, psu)  # cells of every assigned block face
    ntas = list(pd.unique(assigned.nta))
    pos = pd.Series(np.arange(len(assigned)), index=assigned.block_id.to_numpy())
    idx = pos.reindex(blocks.block_id).to_numpy()                      # completed -> row in assigned
    bl_nta = as_nta[idx]
    y = blocks[COLS].to_numpy(float)
    ycount = blocks.y.to_numpy(float)
    n_as = np.bincount(as_nta, minlength=len(prob)).astype(float)
    nta_w = 1.0 / prob
    base = (nta_w * size / n_as)[as_nta]
    if mode == "holes":
        hc = hole_counts(sample, trees)
        rec, hole, li, lt = (np.array([hc[n][k] for n in ntas]) for k in range(4))

    def weights(g, drop=None):
        w0 = g[as_nta] * base
        if drop is not None:
            w0 = w0.copy()
            w0[drop] = 0.0
        a = rake(w0, margins, [(g * nta_w) @ target for _, target in margins])
        if mode == "naive":
            return None, 0.0
        if mode == "holes":
            lost = (g * (li + lt)).sum()
            q = lost / ((g * rec).sum() + (g * hole).sum() * lost / (g * li).sum())
        else:
            ac = a[idx]
            f = lambda q: (ac * (1 - q) ** (-ycount)).sum() - a.sum()
            q = optimize.brentq(f, 0.0, 0.2)
        return a[idx] * (1 - q) ** (-ycount), q

    def point(g, drop=None):
        w, q = weights(g, drop)
        live, gone, dbh_sum, dbh_n, large, plane, oak, rated, poor, manh = w @ y
        return np.array([live, gone, dbh_sum / dbh_n, large, 100 * poor / rated, plane, manh, 100 * oak / live]), q

    ones = np.ones(len(prob))
    theta, q_hat = point(ones)
    if not variance_too:
        res = pd.DataFrame({"quantity": QUANTITIES, "estimate": theta, "ci_low": theta, "ci_high": theta})
        res.attrs["q"] = q_hat
        return res
    certain = prob >= 1.0
    boro = assigned.borough.to_numpy()
    variance = np.zeros(len(theta))
    dof = 0
    for b in pd.unique(boro):
        units = np.unique(as_nta[(boro == b) & ~certain[as_nta]])
        n = len(units)
        if n < 2:
            continue
        dof += n - 1
        reps = np.empty((n, len(theta)))
        for i, u in enumerate(units):
            g = ones.copy()
            g[units] *= n / (n - 1.0)
            g[u] = 0.0
            reps[i] = point(g)[0]
        variance += (n - 1.0) / n * ((reps - theta) ** 2).sum(axis=0)
    for u in np.flatnonzero(certain):
        rows = np.flatnonzero(as_nta == u)
        n = len(rows)
        if n < 2:
            continue
        dof += n - 1
        reps = np.empty((n, len(theta)))
        for i, r in enumerate(rows):
            reps[i] = point(ones, drop=r)[0]
        variance += (1.0 - n / size[u]) * (n - 1.0) / n * ((reps - theta) ** 2).sum(axis=0)
    half = stats.t.ppf(0.975, dof) * np.sqrt(variance)
    res = pd.DataFrame({"quantity": QUANTITIES, "estimate": theta, "ci_low": theta - half, "ci_high": theta + half})
    res.attrs["q"] = q_hat
    return res


if __name__ == "__main__":
    d, mode = sys.argv[1], sys.argv[2]
    frame = pd.read_csv(f"{d}/frame_blocks.csv")
    sample = pd.read_csv(f"{d}/sample_blocks.csv")
    trees = pd.read_csv(f"{d}/trees.csv", keep_default_na=False)
    r = estimate(frame, sample, trees, mode)
    print("q", r.attrs["q"])
    print(r.to_string(index=False))
