"""Seasons of street-tree fieldwork with departures that vary from season to season.

Every value written is a record of the NYC 2015 Street Tree Census or a count of 2005
census records; this module only decides which records a season's files contain and
which documented departures of the fieldwork are applied.
"""
import os
import sys

import numpy as np
import pandas as pd

TASK = "/home/desktopuser/Work/kepler-rosetta/tasks/rosetta/tier2/street-tree-inventory"
sys.path.insert(0, os.path.join(TASK, "authoring", "provenance"))
import design  # noqa: E402

CAP = 60
WORK = "/home/desktopuser/Work/kepler-rosetta/work"
EXAMPLE = dict(stage1="block_faces", dev_share=0.0, dev_offset=3, skip_share=0.0, skip_scale=30, q=0.025,
               n_circ=0, n_cm=0, dup_share=0.06, rate_step=5)


def load():
    frame = pd.read_pickle(os.path.join(WORK, "frame.pkl"))
    trees = pd.read_pickle(os.path.join(WORK, "ftrees.pkl"))
    n = trees.groupby("block_id").size()
    keep = n.index[n <= CAP]
    frame = frame[frame.block_id.isin(keep)].reset_index(drop=True)
    trees = trees[trees.block_id.isin(keep)].sort_values(["block_id", "tree_id"]).reset_index(drop=True)
    return frame, trees


def draw_params(rng):
    return dict(
        stage1=str(rng.choice(["trees_2005", "block_faces"])),
        dev_share=float(rng.choice([0.0, 0.15, 0.3, 0.5])),
        dev_offset=int(rng.choice([1, 3, 8])),
        skip_share=float(rng.choice([0.0, 0.0, 0.15, 0.35])),
        skip_scale=int(rng.choice([20, 30, 45])),
        q=float(rng.choice([0.0, 0.01, 0.02, 0.03, 0.045])),
        n_circ=int(rng.choice([0, 0, 2, 5, 9])),
        n_cm=int(rng.choice([0, 0, 1, 3, 6])),
        dup_share=float(rng.choice([0.0, 0.05, 0.1])),
        rate_step=int(rng.choice([5, 5, 6, 8])),
    )


def draw_season(frame, trees, seed, params=None, details=False):
    rng = np.random.default_rng(seed)
    P = dict(draw_params(rng)) if params is None else dict(params)
    col = ("trees_2005", "sum") if P["stage1"] == "trees_2005" else ("block_id", "size")
    psu = frame.groupby(["borough", "nta"]).agg(size_2005=col).reset_index()
    selected = []
    for borough, n in design.N_NTA.items():
        certain, picked = design.select_ntas(psu[psu.borough == borough], n, rng)
        selected += [(borough, nta) for nta in certain + picked]
    names = np.array(sorted(nta for _, nta in selected))
    pick = lambda k: set(rng.choice(names, k, replace=False)) if k > 0 else set()
    deviating = pick(int(round(P["dev_share"] * len(names))))
    skipping = pick(int(round(P["skip_share"] * len(names))))
    unit_ntas = list(rng.choice(names, P["n_circ"] + P["n_cm"], replace=False)) if P["n_circ"] + P["n_cm"] else []
    circ, cm = set(unit_ntas[: P["n_circ"]]), set(unit_ntas[P["n_circ"]:])
    rows = []
    for borough, nta in selected:
        sub = frame[frame.nta == nta]
        ids = sub.block_id.to_numpy()
        if len(ids) <= design.BLOCKS_PER_NTA:
            take = ids
        elif nta in deviating:
            p = 1.0 / (sub.trees_2005.to_numpy(float) + P["dev_offset"])
            take = rng.choice(ids, design.BLOCKS_PER_NTA, replace=False, p=p / p.sum())
        else:
            take = rng.choice(ids, design.BLOCKS_PER_NTA, replace=False)
        rows += [(int(b), borough, nta) for b in np.sort(take)]
    sb = pd.DataFrame(rows, columns=["block_id", "borough", "nta"])
    sb = sb.merge(frame[["block_id", "trees_2005"]], on="block_id")
    sb["y"] = sb.block_id.map(trees.groupby("block_id").size()).to_numpy()
    p_skip = np.where(sb.nta.isin(skipping), np.minimum(0.85, sb.trees_2005.to_numpy() / P["skip_scale"]), 0.0)
    visited = rng.uniform(size=len(sb)) >= p_skip
    fail_at = rng.geometric(P["q"], size=len(sb)) if P["q"] > 0 else np.full(len(sb), 10**9)
    done = visited & (fail_at > sb.y.to_numpy())
    sb["opened"] = np.where(~visited, 0, np.where(done, sb.y, fail_at))
    sb["state"] = np.where(done, "completed", np.where(visited, "lost", "skipped"))
    sb["disposition"] = np.where(done, "completed", "not_completed")
    device = {nta: 101 + i for i, nta in enumerate(names)}
    sb["device"] = sb.nta.map(device)
    sb = sb.sort_values(["device", "block_id"]).reset_index(drop=True)
    sb["first_no"] = sb.groupby("device").opened.cumsum() - sb.opened + 1

    tr = trees[trees.block_id.isin(sb.block_id[sb.disposition == "completed"])]
    tr = tr.sort_values(["block_id", "tree_id"]).reset_index(drop=True)
    alive = (tr.status == "Alive").to_numpy()
    dbh = tr.tree_dbh.to_numpy()
    big = alive & (dbh >= design.RATE_ALL_FROM) & (dbh <= design.DBH_MAX)
    other = np.flatnonzero(alive & ~big)
    chosen = other[rng.integers(P["rate_step"])::P["rate_step"]]
    rated = big.copy()
    rated[chosen] = True
    entered = np.where(tr.status == "Stump", tr.stump_diam, tr.tree_dbh).astype(float)
    entered = np.where(tr.nta.isin(circ).to_numpy(), np.floor(entered * np.pi + 0.5), entered)
    entered = np.where(tr.nta.isin(cm).to_numpy(), np.floor(entered * 2.54 + 0.5), entered)
    pos = tr.groupby("block_id").cumcount().to_numpy()
    key = sb.set_index("block_id")
    ids = key.device.reindex(tr.block_id).to_numpy() * 10000 + key.first_no.reindex(tr.block_id).to_numpy() + pos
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
    k = int(round(P["dup_share"] * len(with_records)))
    doubled = np.sort(rng.choice(with_records, k, replace=False)) if k else np.array([], dtype=int)
    out["_o"] = 0
    if k:
        copies = out[out.block_id.isin(doubled)].copy()
        copies["_o"] = 1
        out = pd.concat([out, copies], ignore_index=True)
    out = out.sort_values(["block_id", "_o", "tree_id"]).drop(columns="_o").reset_index(drop=True)
    full = sb.copy()
    sb = sb.sort_values("block_id").reset_index(drop=True)[["block_id", "borough", "nta", "disposition"]]
    if details:
        return sb, out, dict(params=P, deviating=sorted(deviating), skipping=sorted(skipping), circ=sorted(circ), cm=sorted(cm),
                             doubled=[int(b) for b in doubled], full=full)
    return sb, out


census_values = design.census_values
