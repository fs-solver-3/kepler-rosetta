#!/usr/bin/env python3
"""Shortcut control: expand the completed block faces and take the protocol at its word.

Usage: python3 estimate.py SEASON_DIR OUT_CSV

No file is checked against the protocol. Neighbourhood probabilities use the written size measure,
completed block faces stand for all block faces of their neighbourhood, records and diameters are used as
entered, every other rated tree counts five times, and intervals come from the spread between
neighbourhoods within a borough.
"""
import sys

import numpy as np
import pandas as pd

N_NTA = {"Manhattan": 16, "Bronx": 20, "Brooklyn": 28, "Queens": 32, "Staten Island": 12}
QUANTITIES = ["live_trees", "dead_and_stumps", "mean_dbh_in", "large_trees", "poor_condition_pct",
              "planetree_live", "manhattan_live", "oak_pct"]


def written_probabilities(frame):
    out = {}
    for borough, n in N_NTA.items():
        size = frame[frame.borough == borough].groupby("nta").trees_2005.sum().astype(float)
        sure = pd.Series(False, index=size.index)
        while True:
            k = n - sure.sum()
            add = ~sure & (size >= size[~sure].sum() / k)
            if not add.any():
                break
            sure |= add
        k = n - sure.sum()
        out.update(dict(zip(size.index, np.where(sure, 1.0, k * size / size[~sure].sum()))))
    return out


def main(season_dir, out_path):
    frame = pd.read_csv(f"{season_dir}/frame_blocks.csv")
    sample = pd.read_csv(f"{season_dir}/sample_blocks.csv")
    trees = pd.read_csv(f"{season_dir}/trees.csv", keep_default_na=False)
    prob = written_probabilities(frame)
    done = sample[sample.disposition == "completed"]
    faces = frame.groupby("nta").size()
    weight = done.nta.map(faces) / done.nta.map(done.groupby("nta").size()) / done.nta.map(prob).clip(lower=1e-9)
    t = trees.merge(done.assign(w=weight.to_numpy())[["block_id", "nta", "borough", "w"]], on="block_id")
    d = t.dbh_in.astype(float)
    live = t.status == "Alive"
    valid = live & (d >= 1) & (d <= 60)
    rated = live & t.condition.isin(["Good", "Fair", "Poor"])
    rw = np.where(valid & (d >= 18), 1.0, 5.0) * rated
    cols = pd.DataFrame({
        "nta": t.nta, "borough": t.borough,
        "live": t.w * live, "gone": t.w * ~live, "dsum": t.w * d * valid, "dn": t.w * valid,
        "large": t.w * (valid & (d >= 24)), "plane": t.w * (live & (t.species == "Platanus x acerifolia")),
        "oak": t.w * (live & t.species.str.startswith("Quercus")), "rated": t.w * rw,
        "poor": t.w * rw * (t.condition == "Poor"), "manh": t.w * (live & (t.borough == "Manhattan")),
    })
    by = cols.groupby(["borough", "nta"]).sum()
    tot = by.sum()

    def spread(z):
        """Variance of a total of neighbourhood contributions, boroughs as strata."""
        v = 0.0
        for _, g in z.groupby(level=0):
            n = len(g)
            if n > 1:
                v += n / (n - 1.0) * ((g - g.mean()) ** 2).sum()
        return v

    est = {
        "live_trees": tot.live, "dead_and_stumps": tot.gone, "mean_dbh_in": tot.dsum / tot.dn, "large_trees": tot.large,
        "poor_condition_pct": 100 * tot.poor / tot.rated, "planetree_live": tot.plane, "manhattan_live": tot.manh,
        "oak_pct": 100 * tot.oak / tot.live,
    }
    lin = {
        "live_trees": by.live, "dead_and_stumps": by.gone, "mean_dbh_in": (by.dsum - est["mean_dbh_in"] * by.dn) / tot.dn,
        "large_trees": by.large, "poor_condition_pct": 100 * (by.poor - tot.poor / tot.rated * by.rated) / tot.rated,
        "planetree_live": by.plane, "manhattan_live": by.manh, "oak_pct": 100 * (by.oak - tot.oak / tot.live * by.live) / tot.live,
    }
    rows = []
    for q in QUANTITIES:
        half = 1.96 * np.sqrt(spread(lin[q]))
        rows.append((q, est[q], est[q] - half, est[q] + half))
    pd.DataFrame(rows, columns=["quantity", "estimate", "ci_low", "ci_high"]).to_csv(out_path, index=False, float_format="%.6f")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
