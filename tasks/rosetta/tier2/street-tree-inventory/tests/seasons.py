"""Seasons of the street-tree sample inventory, drawn from the sealed population.

Every value written to a season's files is a record of the NYC 2015 Street Tree
Census or a count of 2005 Street Tree Census records. This module only decides
which records a season contains and which of the recorded departures from the
protocol are applied to it. A season is a pure function of (population, seed):
the verifier draws the held-out seasons with it and checks their digests against
season_digests.csv, and authoring/provenance uses the same code.
"""
import csv
import gzip
import hashlib
import io
import os

import numpy as np

BOROUGHS = ("Manhattan", "Bronx", "Brooklyn", "Queens", "Staten Island")
N_NTA = {"Manhattan": 16, "Bronx": 20, "Brooklyn": 28, "Queens": 32, "Staten Island": 12}
BLOCKS_PER_NTA = 60
RATE_ALL_FROM, DBH_MIN, DBH_MAX, LARGE_FROM = 18, 1, 60, 24
QUANTITIES = (
    "live_trees",
    "dead_and_stumps",
    "mean_dbh_in",
    "large_trees",
    "poor_condition_pct",
    "planetree_live",
    "manhattan_live",
    "oak_pct",
)
# The example season shipped to the solver: departures 1, 4 and 5 only.
EXAMPLE = dict(stage1="block_faces", dev_share=0.0, dev_offset=3, skip_share=0.0, skip_scale=30, q=0.025,
               n_circ=0, n_cm=0, dup_share=0.06, rate_step=5)


class Population:
    """Frame and tree records, held as arrays sorted by block face and record."""

    def __init__(self, frame_rows, tree_cols):
        self.block_id = np.array([r[0] for r in frame_rows], dtype=np.int64)
        self.borough = np.array([r[1] for r in frame_rows], dtype=object)
        self.nta = np.array([r[2] for r in frame_rows], dtype=object)
        self.x = np.array([r[3] for r in frame_rows], dtype=np.int64)
        assert np.all(np.diff(self.block_id) > 0)
        self.t_block, self.t_id, self.status, self.dbh, self.stump, self.health, self.species = tree_cols
        order_ok = np.all((np.diff(self.t_block) > 0) | ((np.diff(self.t_block) == 0) & (np.diff(self.t_id) > 0)))
        assert order_ok
        self.start = np.searchsorted(self.t_block, self.block_id, side="left")
        self.count = np.searchsorted(self.t_block, self.block_id, side="right") - self.start
        assert self.count.min() >= 1 and self.count.sum() == len(self.t_block)
        self.ntas = {}
        for b in BOROUGHS:
            names = sorted(set(self.nta[self.borough == b]))
            self.ntas[b] = names
        self.rows_of = {n: np.flatnonzero(self.nta == n) for b in BOROUGHS for n in self.ntas[b]}


def load_population(directory):
    with open(os.path.join(directory, "frame_blocks.csv"), newline="", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    assert rows[0] == ["block_id", "borough", "nta", "trees_2005"]
    frame = [(int(r[0]), r[1], r[2], int(r[3])) for r in rows[1:]]
    with gzip.open(os.path.join(directory, "trees.csv.gz"), "rt", newline="", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    assert rows[0] == ["block_id", "tree_id", "status", "tree_dbh", "stump_diam", "health", "species"]
    body = rows[1:]
    cols = (
        np.array([int(r[0]) for r in body], dtype=np.int64),
        np.array([int(r[1]) for r in body], dtype=np.int64),
        np.array([r[2] for r in body], dtype=object),
        np.array([int(r[3]) for r in body], dtype=np.int64),
        np.array([int(r[4]) for r in body], dtype=np.int64),
        np.array([r[5] for r in body], dtype=object),
        np.array([r[6] for r in body], dtype=object),
    )
    return Population(frame, cols)


def census_values(pop):
    """The eight quantities counted over every record of the population, as decimal text."""
    alive = pop.status == "Alive"
    valid = alive & (pop.dbh >= DBH_MIN) & (pop.dbh <= DBH_MAX)
    rated = alive & (pop.health != "")
    boro_of_tree = np.repeat(pop.borough, pop.count)
    oak = np.array([s.startswith("Quercus") for s in pop.species])
    values = {
        "live_trees": int(alive.sum()),
        "dead_and_stumps": int((~alive).sum()),
        "mean_dbh_in": float(pop.dbh[valid].sum() / valid.sum()),
        "large_trees": int((valid & (pop.dbh >= LARGE_FROM)).sum()),
        "poor_condition_pct": float(100.0 * (alive & (pop.health == "Poor")).sum() / rated.sum()),
        "planetree_live": int((alive & (pop.species == "Platanus x acerifolia")).sum()),
        "manhattan_live": int((alive & (boro_of_tree == "Manhattan")).sum()),
        "oak_pct": float(100.0 * (alive & oak).sum() / alive.sum()),
    }
    return {k: (str(v) if isinstance(v, int) else repr(v)) for k, v in values.items()}


def draw_params(rng):
    """Which departures a season has, and to what extent."""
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
        rate_step=int(rng.choice([5, 10, 15, 20])),
    )


def _select_ntas(names, size, n, rng):
    """Protocol stage 1: units taken outright, then systematic size-proportional selection."""
    names = list(names)
    size = np.asarray(size, dtype=float)
    certain = np.zeros(len(names), dtype=bool)
    while True:
        k = n - certain.sum()
        big = (~certain) & (size >= size[~certain].sum() / k)
        if not big.any():
            break
        certain |= big
    k = n - int(certain.sum())
    rest = np.flatnonzero(~certain)
    step = size[rest].sum() / k
    start = rng.uniform(0, step)
    points = start + step * np.arange(k)
    cum = np.cumsum(size[rest])
    picked = rest[np.searchsorted(cum, points, side="right")]
    assert len(set(picked.tolist())) == k
    return [names[i] for i in np.flatnonzero(certain)] + [names[i] for i in picked]


def draw_season(pop, seed, params=None, details=False):
    """Return (sample rows, tree rows) of one season; with details, also what was done."""
    rng = np.random.default_rng(seed)
    P = draw_params(rng) if params is None else dict(params)
    selected = []
    for borough in BOROUGHS:
        names = pop.ntas[borough]
        if P["stage1"] == "trees_2005":
            size = [pop.x[pop.rows_of[n]].sum() for n in names]
        else:
            size = [len(pop.rows_of[n]) for n in names]
        selected += [(borough, n) for n in _select_ntas(names, size, N_NTA[borough], rng)]
    names = np.array(sorted(n for _, n in selected), dtype=object)

    def pick(k):
        return set(rng.choice(names, k, replace=False).tolist()) if k > 0 else set()

    deviating = pick(int(round(P["dev_share"] * len(names))))
    skipping = pick(int(round(P["skip_share"] * len(names))))
    k_unit = P["n_circ"] + P["n_cm"]
    unit_ntas = rng.choice(names, k_unit, replace=False).tolist() if k_unit else []
    circ, cm = set(unit_ntas[: P["n_circ"]]), set(unit_ntas[P["n_circ"]:])

    rows = []
    for _, nta in selected:
        idx = pop.rows_of[nta]
        if len(idx) <= BLOCKS_PER_NTA:
            take = idx
        elif nta in deviating:
            p = 1.0 / (pop.x[idx].astype(float) + P["dev_offset"])
            take = rng.choice(idx, BLOCKS_PER_NTA, replace=False, p=p / p.sum())
        else:
            take = rng.choice(idx, BLOCKS_PER_NTA, replace=False)
        rows.append(np.sort(take))
    rows = np.concatenate(rows)                      # frame rows of the assigned block faces
    nta = pop.nta[rows]
    y = pop.count[rows]
    is_skip = np.array([n in skipping for n in nta])
    p_skip = np.where(is_skip, np.minimum(0.85, pop.x[rows] / P["skip_scale"]), 0.0)
    visited = rng.uniform(size=len(rows)) >= p_skip
    fail_at = rng.geometric(P["q"], size=len(rows)) if P["q"] > 0 else np.full(len(rows), 10**9)
    done = visited & (fail_at > y)
    opened = np.where(~visited, 0, np.where(done, y, fail_at))
    device_of = {n: 101 + i for i, n in enumerate(names)}
    device = np.array([device_of[n] for n in nta])
    order = np.lexsort((pop.block_id[rows], device))  # handheld, then block face
    rows, nta, y, visited, done, opened, device = (a[order] for a in (rows, nta, y, visited, done, opened, device))
    first_no = np.empty(len(rows), dtype=np.int64)
    for d in np.unique(device):
        m = device == d
        first_no[m] = np.cumsum(opened[m]) - opened[m] + 1

    # tree records of the completed block faces, in order of block face
    comp = np.flatnonzero(done)
    comp = comp[np.argsort(pop.block_id[rows[comp]], kind="stable")]
    counts = y[comp]
    offs = np.cumsum(counts) - counts
    pos = np.arange(counts.sum()) - np.repeat(offs, counts)
    src = np.repeat(pop.start[rows[comp]], counts) + pos
    t_block = pop.t_block[src]
    alive = pop.status[src] == "Alive"
    dbh = pop.dbh[src]
    big = alive & (dbh >= RATE_ALL_FROM) & (dbh <= DBH_MAX)
    other = np.flatnonzero(alive & ~big)
    rated = big.copy()
    rated[other[rng.integers(P["rate_step"])::P["rate_step"]]] = True
    entered = np.where(pop.status[src] == "Stump", pop.stump[src], dbh).astype(float)
    t_nta = np.repeat(nta[comp], counts)
    in_circ = np.array([n in circ for n in t_nta], dtype=bool)
    in_cm = np.array([n in cm for n in t_nta], dtype=bool)
    entered = np.where(in_circ, np.floor(entered * np.pi + 0.5), entered)
    entered = np.where(in_cm, np.floor(entered * 2.54 + 0.5), entered)
    tree_id = np.repeat(device[comp] * 10000 + first_no[comp], counts) + pos
    condition = np.where(rated, pop.health[src], "")
    k_dup = int(round(P["dup_share"] * len(comp)))
    doubled = np.sort(rng.choice(pop.block_id[rows[comp]], k_dup, replace=False)) if k_dup else np.array([], dtype=np.int64)
    is_dup = np.isin(pop.block_id[rows[comp]], doubled)

    tree_rows = []
    lo = 0
    species = pop.species[src]
    status = pop.status[src]
    for j in range(len(comp)):
        hi = lo + counts[j]
        chunk = [(int(t_block[i]), int(tree_id[i]), status[i], int(entered[i]), species[i], condition[i]) for i in range(lo, hi)]
        tree_rows += chunk
        if is_dup[j]:
            tree_rows += chunk          # a repeat upload: the same records again
        lo = hi
    by_block = np.argsort(pop.block_id[rows], kind="stable")
    sample_rows = [(int(pop.block_id[rows[i]]), pop.borough[rows[i]], nta[i], "completed" if done[i] else "not_completed")
                   for i in by_block]
    if not details:
        return sample_rows, tree_rows
    state = np.where(done, "completed", np.where(visited, "lost", "passed_over"))
    info = dict(params=P, deviating=sorted(deviating), skipping=sorted(skipping), circ=sorted(circ), cm=sorted(cm),
                doubled=[int(b) for b in doubled],
                states={s: int((state == s).sum()) for s in ("completed", "lost", "passed_over")})
    return sample_rows, tree_rows, info


def _csv_bytes(header, rows):
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")


def season_files(sample_rows, tree_rows):
    """The two season-specific files as bytes."""
    return (
        _csv_bytes(["block_id", "borough", "nta", "disposition"], sample_rows),
        _csv_bytes(["block_id", "tree_id", "status", "dbh_in", "species", "condition"], tree_rows),
    )


def digest(sample_bytes, trees_bytes):
    h = hashlib.sha256()
    h.update(sample_bytes)
    h.update(b"\0")
    h.update(trees_bytes)
    return h.hexdigest()
