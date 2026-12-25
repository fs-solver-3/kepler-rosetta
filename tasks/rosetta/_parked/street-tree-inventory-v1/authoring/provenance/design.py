"""Frame construction and sample selection for the street-tree sample inventory.

Every value written to the task inputs is a record of the NYC 2015 Street Tree
Census or a count of 2005 Street Tree Census records; this module only decides
which census records are kept.
"""
import glob
import os

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "raw")

BOROUGH = {"MN": "Manhattan", "BX": "Bronx", "BK": "Brooklyn", "QN": "Queens", "SI": "Staten Island"}
N_NTA = {"Manhattan": 16, "Bronx": 20, "Brooklyn": 28, "Queens": 32, "Staten Island": 12}
BLOCKS_PER_NTA = 60
SEASON_END = "2015-12-31"
MATCH_FT = 150.0
DBH_MIN, DBH_MAX = 1, 60
RATE_ALL_FROM = 18
RATE_STEP = 5
DEVIATING_SHARE = 0.30   # share of selected neighbourhoods whose block faces were not drawn at random
DEVIATION_OFFSET = 3     # there, selection probability is proportional to 1 / (trees_2005 + 3)
GIRTH_NTAS = 6           # neighbourhoods whose crews entered circumference instead of diameter
DUPLICATE_SHARE = 0.08   # share of completed block faces whose records were uploaded twice
DUPLICATE_ID_START = 800001


def load_census():
    t15 = pd.concat(
        [pd.read_csv(f, dtype={"nta": str}) for f in sorted(glob.glob(os.path.join(RAW, "t15_*.csv")))],
        ignore_index=True,
    )
    t05 = pd.concat(
        [pd.read_csv(f, dtype={"nta": str}) for f in sorted(glob.glob(os.path.join(RAW, "t05_*.csv")))],
        ignore_index=True,
    )
    assert len(t15) == 683788 and t15.tree_id.is_unique
    assert len(t05) == 592372 and t05.objectid.is_unique
    return t15, t05


def build_frame(t15, t05):
    """Block faces first recorded in the 2015 field season, with 2005 counts."""
    t15 = t15.copy()
    t15["date"] = pd.to_datetime(t15.created_at)
    valid = (t05.x_sp > 900000) & (t05.y_sp > 100000)
    tree = cKDTree(t15[["x_sp", "y_sp"]].to_numpy())
    dist, idx = tree.query(t05.loc[valid, ["x_sp", "y_sp"]].to_numpy())
    matched = pd.Series(t15.block_id.to_numpy()[idx[dist <= MATCH_FT]]).value_counts()

    def mode(s):
        vc = s.value_counts()
        return sorted(vc[vc == vc.iloc[0]].index)[0]

    blocks = t15.groupby("block_id").agg(first=("date", "min"), nta=("nta", mode))
    blocks["trees_2005"] = matched.reindex(blocks.index).fillna(0).astype(int)
    blocks = blocks[blocks["first"] <= SEASON_END].drop(columns="first")
    blocks["borough"] = blocks.nta.str[:2].map(BOROUGH)
    assert blocks.borough.notna().all()
    blocks = blocks.reset_index().sort_values("block_id").reset_index(drop=True)
    return blocks[["block_id", "borough", "nta", "trees_2005"]]


def frame_trees(t15, frame):
    keep = t15[t15.block_id.isin(frame.block_id)].copy()
    keep = keep.merge(frame[["block_id", "borough", "nta"]], on="block_id", suffixes=("_rec", ""))
    return keep.sort_values(["block_id", "tree_id"]).reset_index(drop=True)


def select_ntas(psu, n, rng):
    """Size-proportional systematic selection with units taken outright first."""
    psu = psu.sort_values("nta")
    certain = []
    rest = psu
    while True:
        k = n - len(certain)
        cut = rest.size_2005.sum() / k
        big = rest[rest.size_2005 >= cut]
        if big.empty:
            break
        certain += list(big.nta)
        rest = rest[~rest.nta.isin(big.nta)]
    k = n - len(certain)
    step = rest.size_2005.sum() / k
    start = rng.uniform(0, step)
    points = start + step * np.arange(k)
    cum = rest.size_2005.cumsum().to_numpy()
    picked = list(rest.nta.to_numpy()[np.searchsorted(cum, points, side="right")])
    assert len(set(picked)) == k
    return certain, picked


def completion_probability(trees_2005, borough):
    p = 0.97 - 0.03 * np.minimum(trees_2005, 20)
    return np.where(borough == "Manhattan", 0.92 * p, p)


def draw_sample(frame, trees, rng, details=False):
    """Return (sample_blocks, tree records of completed blocks with ratings).

    Four departures from the written protocol are built in. Neighbourhoods
    are drawn with probability proportional to their number of block faces,
    not to their 2005 tree count. The records of 8% of the completed block
    faces appear twice, the copies carrying new record identifiers. In 30% of the
    selected neighbourhoods the block faces are drawn without replacement with
    probability proportional to 1 / (trees_2005 + 3), which favours sparsely
    planted block faces, instead of with equal probability. In six selected neighbourhoods the diameter column holds the
    trunk circumference (diameter x pi, rounded to a whole inch).
    """
    psu = frame.groupby(["borough", "nta"]).agg(size_2005=("block_id", "size")).reset_index()
    selected = []
    for borough, n in N_NTA.items():
        certain, picked = select_ntas(psu[psu.borough == borough], n, rng)
        selected += [(borough, nta) for nta in certain + picked]
    names = np.array([nta for _, nta in selected])
    deviating = set(rng.choice(names, int(round(DEVIATING_SHARE * len(names))), replace=False))
    girth = set(rng.choice(names, GIRTH_NTAS, replace=False))
    rows = []
    for borough, nta in selected:
        sub = frame[frame.nta == nta]
        ids = sub.block_id.to_numpy()
        if len(ids) <= BLOCKS_PER_NTA:
            take = ids
        elif nta in deviating:
            p = 1.0 / (sub.trees_2005.to_numpy(float) + DEVIATION_OFFSET)
            take = rng.choice(ids, BLOCKS_PER_NTA, replace=False, p=p / p.sum())
        else:
            take = rng.choice(ids, BLOCKS_PER_NTA, replace=False)
        rows += [(int(b), borough, nta) for b in np.sort(take)]
    sb = pd.DataFrame(rows, columns=["block_id", "borough", "nta"])
    sb = sb.merge(frame[["block_id", "trees_2005"]], on="block_id")
    done = rng.uniform(size=len(sb)) < completion_probability(sb.trees_2005.to_numpy(), sb.borough.to_numpy())
    sb["disposition"] = np.where(done, "completed", "not_completed")
    sb = sb.sort_values("block_id").reset_index(drop=True)

    tr = trees[trees.block_id.isin(sb.block_id[sb.disposition == "completed"])]
    tr = tr.sort_values(["block_id", "tree_id"]).reset_index(drop=True)
    alive = (tr.status == "Alive").to_numpy()
    dbh = tr.tree_dbh.to_numpy()
    big = alive & (dbh >= RATE_ALL_FROM) & (dbh <= DBH_MAX)
    other = np.flatnonzero(alive & ~big)
    chosen = other[rng.integers(RATE_STEP)::RATE_STEP]
    rated = big.copy()
    rated[chosen] = True
    entered = np.where(tr.status == "Stump", tr.stump_diam, tr.tree_dbh).astype(float)
    as_girth = tr.nta.isin(girth).to_numpy()
    entered = np.where(as_girth, np.floor(entered * np.pi + 0.5), entered)
    out = pd.DataFrame(
        {
            "block_id": tr.block_id.to_numpy(),
            "tree_id": tr.tree_id.to_numpy(),
            "status": tr.status.to_numpy(),
            "dbh_in": entered.astype(int),
            "species": tr.spc_latin.fillna("").to_numpy(),
            "condition": np.where(rated, tr.health.fillna("").to_numpy(), ""),
        }
    )
    with_records = np.unique(out.block_id.to_numpy())
    doubled = np.sort(rng.choice(with_records, int(round(DUPLICATE_SHARE * len(with_records))), replace=False))
    copies = out[out.block_id.isin(doubled)].copy()
    copies["tree_id"] = DUPLICATE_ID_START + np.arange(len(copies))
    out = pd.concat([out, copies], ignore_index=True).sort_values(["block_id", "tree_id"]).reset_index(drop=True)
    sb = sb[["block_id", "borough", "nta", "disposition"]]
    if details:
        return sb, out, {"deviating": sorted(deviating), "girth": sorted(girth), "doubled": [int(b) for b in doubled]}
    return sb, out


def census_values(trees):
    """The eight requested quantities computed from every frame record."""
    alive = trees[trees.status == "Alive"]
    valid = alive[(alive.tree_dbh >= DBH_MIN) & (alive.tree_dbh <= DBH_MAX)]
    return {
        "live_trees": float(len(alive)),
        "dead_and_stumps": float((trees.status != "Alive").sum()),
        "mean_dbh_in": float(valid.tree_dbh.mean()),
        "large_trees": float((valid.tree_dbh >= 24).sum()),
        "poor_condition_pct": float(100 * (alive.health == "Poor").sum() / alive.health.notna().sum()),
        "planetree_live": float((alive.spc_latin == "Platanus x acerifolia").sum()),
        "manhattan_live": float((alive.borough == "Manhattan").sum()),
        "oak_pct": float(100 * alive.spc_latin.fillna("").str.startswith("Quercus").mean()),
    }
