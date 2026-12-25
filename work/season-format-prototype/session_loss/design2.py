"""Prototype sample design with session loss (outcome-dependent non-completion).

Same census records and frame as the shipped task, with three changes:
  * block faces with more than CAP tree records are left out of the population;
  * an assigned block face is lost when its handheld session breaks off: every
    record save fails independently with probability Q, the session is lost at
    the first failure and nothing of it is received;
  * variant "holes": record identifiers are handheld number + running number
    given when a record is opened, so lost sessions leave holes;
    variant "plain": census identifiers, no trace of the lost sessions.
"""
import os
import sys

import numpy as np
import pandas as pd

TASK = "/home/desktopuser/Work/kepler-rosetta/tasks/rosetta/tier2/street-tree-inventory"
sys.path.insert(0, os.path.join(TASK, "authoring", "provenance"))
import design  # noqa: E402

CAP = 60
Q = 0.03
WORK = "/home/desktopuser/Work/kepler-rosetta/work"


def load():
    frame = pd.read_pickle(os.path.join(WORK, "frame.pkl"))
    trees = pd.read_pickle(os.path.join(WORK, "ftrees.pkl"))
    n = trees.groupby("block_id").size()
    keep = n.index[n <= CAP]
    frame = frame[frame.block_id.isin(keep)].reset_index(drop=True)
    trees = trees[trees.block_id.isin(keep)].sort_values(["block_id", "tree_id"]).reset_index(drop=True)
    return frame, trees


def draw_sample(frame, trees, rng, variant="holes", details=False, q=Q):
    psu = frame.groupby(["borough", "nta"]).agg(size_2005=("block_id", "size")).reset_index()
    selected = []
    for borough, n in design.N_NTA.items():
        certain, picked = design.select_ntas(psu[psu.borough == borough], n, rng)
        selected += [(borough, nta) for nta in certain + picked]
    names = np.array([nta for _, nta in selected])
    deviating = set(rng.choice(names, int(round(design.DEVIATING_SHARE * len(names))), replace=False))
    girth = set(rng.choice(names, design.GIRTH_NTAS, replace=False))
    rows = []
    for borough, nta in selected:
        sub = frame[frame.nta == nta]
        ids = sub.block_id.to_numpy()
        if len(ids) <= design.BLOCKS_PER_NTA:
            take = ids
        elif nta in deviating:
            p = 1.0 / (sub.trees_2005.to_numpy(float) + design.DEVIATION_OFFSET)
            take = rng.choice(ids, design.BLOCKS_PER_NTA, replace=False, p=p / p.sum())
        else:
            take = rng.choice(ids, design.BLOCKS_PER_NTA, replace=False)
        rows += [(int(b), borough, nta) for b in np.sort(take)]
    sb = pd.DataFrame(rows, columns=["block_id", "borough", "nta"])
    count = trees.groupby("block_id").size()
    sb["y"] = sb.block_id.map(count).to_numpy()
    fail_at = rng.geometric(q, size=len(sb))          # index of the first failing save
    done = fail_at > sb.y.to_numpy()
    sb["opened"] = np.where(done, sb.y, fail_at)      # records opened in the session
    sb["disposition"] = np.where(done, "completed", "not_completed")
    device = {nta: 101 + i for i, nta in enumerate(sorted(names))}
    sb["device"] = sb.nta.map(device)
    sb = sb.sort_values(["device", "block_id"]).reset_index(drop=True)
    sb["first_no"] = sb.groupby("device").opened.cumsum() - sb.opened + 1

    tr = trees[trees.block_id.isin(sb.block_id[sb.disposition == "completed"])]
    tr = tr.sort_values(["block_id", "tree_id"]).reset_index(drop=True)
    alive = (tr.status == "Alive").to_numpy()
    dbh = tr.tree_dbh.to_numpy()
    big = alive & (dbh >= design.RATE_ALL_FROM) & (dbh <= design.DBH_MAX)
    other = np.flatnonzero(alive & ~big)
    chosen = other[rng.integers(design.RATE_STEP)::design.RATE_STEP]
    rated = big.copy()
    rated[chosen] = True
    entered = np.where(tr.status == "Stump", tr.stump_diam, tr.tree_dbh).astype(float)
    as_girth = tr.nta.isin(girth).to_numpy()
    entered = np.where(as_girth, np.floor(entered * np.pi + 0.5), entered)
    if variant == "holes":
        pos = tr.groupby("block_id").cumcount().to_numpy()
        key = sb.set_index("block_id")
        ids = key.device.reindex(tr.block_id).to_numpy() * 10000 + key.first_no.reindex(tr.block_id).to_numpy() + pos
    else:
        ids = tr.tree_id.to_numpy()
    out = pd.DataFrame(
        {
            "block_id": tr.block_id.to_numpy(),
            "tree_id": ids,
            "status": tr.status.to_numpy(),
            "dbh_in": entered.astype(int),
            "species": tr.spc_latin.fillna("").to_numpy(),
            "condition": np.where(rated, tr.health.fillna("").to_numpy(), ""),
        }
    )
    with_records = np.unique(out.block_id.to_numpy())
    doubled = np.sort(rng.choice(with_records, int(round(design.DUPLICATE_SHARE * len(with_records))), replace=False))
    copies = out[out.block_id.isin(doubled)].copy()
    if variant == "holes":
        # a repeat upload of the same session: the same rows again, after the first copy
        copies["_o"] = 1
        out["_o"] = 0
        out = pd.concat([out, copies], ignore_index=True)
        out = out.sort_values(["block_id", "_o", "tree_id"]).drop(columns="_o").reset_index(drop=True)
    else:
        copies["tree_id"] = design.DUPLICATE_ID_START + np.arange(len(copies))
        out = pd.concat([out, copies], ignore_index=True).sort_values(["block_id", "tree_id"]).reset_index(drop=True)
    full = sb.copy()
    sb = sb.sort_values("block_id").reset_index(drop=True)[["block_id", "borough", "nta", "disposition"]]
    if details:
        return sb, out, {"deviating": sorted(deviating), "girth": sorted(girth), "doubled": [int(b) for b in doubled], "full": full}
    return sb, out


census_values = design.census_values
