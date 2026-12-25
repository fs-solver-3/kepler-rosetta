"""From the census pages in raw/ to the sealed population and the example season.

Usage: python3 build_population.py

Writes
  tests/population/frame_blocks.csv   every block face of the population
  tests/population/trees.csv.gz       every tree record of the population
  tests/census_values.csv             the eight quantities counted over all of it
  environment/data/season_a/*.csv     the example season (seeds.EXAMPLE_SEED)
See SOURCES.md for the sources and every preparation step.
"""
import csv
import glob
import gzip
import os
import sys

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
RAW = os.path.join(HERE, "raw")
sys.path[:0] = [os.path.join(ROOT, "tests"), HERE]
import seasons  # noqa: E402
import seeds  # noqa: E402

BOROUGH = {"MN": "Manhattan", "BX": "Bronx", "BK": "Brooklyn", "QN": "Queens", "SI": "Staten Island"}
SEASON_END = "2015-12-31"
MATCH_FT = 150.0
MAX_RECORDS = 60


def load_census():
    t15 = pd.concat([pd.read_csv(f, dtype={"nta": str}) for f in sorted(glob.glob(os.path.join(RAW, "t15_*.csv")))], ignore_index=True)
    t05 = pd.concat([pd.read_csv(f, dtype={"nta": str}) for f in sorted(glob.glob(os.path.join(RAW, "t05_*.csv")))], ignore_index=True)
    assert len(t15) == 683788 and t15.tree_id.is_unique
    assert len(t05) == 592372 and t05.objectid.is_unique
    return t15, t05


def build_frame(t15, t05):
    """Block faces first recorded in the 2015 field season with at most MAX_RECORDS records, and their 2005 counts."""
    t15 = t15.copy()
    t15["date"] = pd.to_datetime(t15.created_at)
    valid = (t05.x_sp > 900000) & (t05.y_sp > 100000)
    tree = cKDTree(t15[["x_sp", "y_sp"]].to_numpy())
    dist, idx = tree.query(t05.loc[valid, ["x_sp", "y_sp"]].to_numpy())
    matched = pd.Series(t15.block_id.to_numpy()[idx[dist <= MATCH_FT]]).value_counts()

    def mode(s):
        vc = s.value_counts()
        return sorted(vc[vc == vc.iloc[0]].index)[0]

    blocks = t15.groupby("block_id").agg(first=("date", "min"), nta=("nta", mode), records=("tree_id", "size"))
    blocks["trees_2005"] = matched.reindex(blocks.index).fillna(0).astype(int)
    in_season = blocks["first"] <= SEASON_END
    kept = in_season & (blocks.records <= MAX_RECORDS)
    print("block faces in the season:", int(in_season.sum()), "left out for more than", MAX_RECORDS, "records:", int((in_season & ~kept).sum()))
    blocks = blocks[kept].drop(columns=["first", "records"])
    blocks["borough"] = blocks.nta.str[:2].map(BOROUGH)
    assert blocks.borough.notna().all()
    blocks = blocks.reset_index().sort_values("block_id").reset_index(drop=True)
    return blocks[["block_id", "borough", "nta", "trees_2005"]]


def main():
    t15, t05 = load_census()
    frame = build_frame(t15, t05)
    trees = t15[t15.block_id.isin(frame.block_id)].sort_values(["block_id", "tree_id"]).reset_index(drop=True)
    pop_dir = os.path.join(ROOT, "tests", "population")
    os.makedirs(pop_dir, exist_ok=True)
    kw = dict(index=False, lineterminator="\n")
    frame.to_csv(os.path.join(pop_dir, "frame_blocks.csv"), **kw)
    out = pd.DataFrame(
        {
            "block_id": trees.block_id,
            "tree_id": trees.tree_id,
            "status": trees.status,
            "tree_dbh": trees.tree_dbh.astype(int),
            "stump_diam": trees.stump_diam.astype(int),
            "health": trees.health.fillna(""),
            "species": trees.spc_latin.fillna(""),
        }
    )
    with gzip.GzipFile(os.path.join(pop_dir, "trees.csv.gz"), "wb", mtime=0) as fh:
        fh.write(out.to_csv(**kw).encode("utf-8"))
    pop = seasons.load_population(pop_dir)
    values = seasons.census_values(pop)
    with open(os.path.join(ROOT, "tests", "census_values.csv"), "w", newline="\n", encoding="utf-8") as fh:
        fh.write("quantity,census_value\n")
        for q in seasons.QUANTITIES:
            fh.write(f"{q},{values[q]}\n")
    sample_rows, tree_rows, info = seasons.draw_season(pop, seeds.EXAMPLE_SEED, seasons.EXAMPLE, details=True)
    sample_bytes, trees_bytes = seasons.season_files(sample_rows, tree_rows)
    d = os.path.join(ROOT, "environment", "data", "season_a")
    os.makedirs(d, exist_ok=True)
    frame.to_csv(os.path.join(d, "frame_blocks.csv"), **kw)
    open(os.path.join(d, "sample_blocks.csv"), "wb").write(sample_bytes)
    open(os.path.join(d, "trees.csv"), "wb").write(trees_bytes)
    print("population:", len(frame), "block faces,", len(out), "records")
    print("census values:", values)
    print("example season:", info["states"], "rows in trees.csv:", len(tree_rows), "repeat uploads:", len(info["doubled"]))


if __name__ == "__main__":
    main()
