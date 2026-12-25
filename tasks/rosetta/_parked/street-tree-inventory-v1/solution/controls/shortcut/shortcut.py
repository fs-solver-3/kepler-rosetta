"""Shortcut: scale the completed block faces up to the frame.

Every completed block face is treated as one draw of a simple random sample of
block faces, and every tree as one draw of a simple random sample of trees.
The selection probabilities, the unfinished block faces and the rating
subsample are ignored.
"""
import sys

import numpy as np
import pandas as pd

data, out = sys.argv[1], sys.argv[2]
frame = pd.read_csv(f"{data}/frame_blocks.csv")
sample = pd.read_csv(f"{data}/sample_blocks.csv")
trees = pd.read_csv(f"{data}/trees.csv", keep_default_na=False)
done = sample[sample.disposition == "completed"]
live = trees.status == "Alive"
valid = live & trees.dbh_in.between(1, 60)
rated = live & trees.condition.isin(["Good", "Fair", "Poor"])
manhattan = trees.block_id.isin(done.block_id[done.borough == "Manhattan"])


def total(flag):
    per_block = flag.groupby(trees.block_id).sum().reindex(done.block_id, fill_value=0).to_numpy(float)
    est = len(frame) * per_block.mean()
    half = 1.96 * len(frame) * per_block.std(ddof=1) / np.sqrt(len(per_block))
    return est, est - half, est + half


def mean(values):
    values = np.asarray(values, float)
    est = values.mean()
    half = 1.96 * values.std(ddof=1) / np.sqrt(len(values))
    return est, est - half, est + half


rows = {
    "live_trees": total(live),
    "dead_and_stumps": total(~live),
    "mean_dbh_in": mean(trees.dbh_in[valid]),
    "large_trees": total(valid & (trees.dbh_in >= 24)),
    "poor_condition_pct": mean(100.0 * (trees.condition[rated] == "Poor")),
    "planetree_live": total(live & (trees.species == "Platanus x acerifolia")),
    "manhattan_live": total(live & manhattan),
    "oak_pct": mean(100.0 * trees.species[live].str.startswith("Quercus")),
}
with open(out, "w", newline="\n", encoding="utf-8") as fh:
    fh.write("quantity,estimate,ci_low,ci_high\n")
    for name, (est, low, high) in rows.items():
        fh.write(f"{name},{est:.6f},{low:.6f},{high:.6f}\n")
