#!/usr/bin/env python3
"""Build the shipped inputs from the raw USWTDB.

From raw/uswtdb_V9_1_20260928.csv this script
  1. selects the target population (universe filter),
  2. simulates membership of each turbine on four overlapping lists by the
     documented capture process (covariate-driven coverage plus one residual
     list dependence), using a fixed random seed,
  3. writes environment/data/captures.csv (one row per turbine on >=1 list, with
     real turbine attributes) and environment/data/REGISTRIES.md, and
  4. writes tests/population_values.csv (the true population counts of the seven
     scored quantities; these do not depend on the seed).

The real measured values (state, county, year, project and turbine attributes)
are taken unchanged from the USWTDB. Only the list-membership fields are produced
here, as the sampling/compilation design of the task; see SOURCES.md.

Usage: python3 make_inputs.py <raw_csv> <out_root> [seed]
"""
import sys
import os
import csv
import math
import numpy as np

# ---- capture process constants (documented in SOURCES.md) -------------------
BASE = (-0.2, -0.9, -1.1, -1.3)   # list intercepts A,B,C,D
STATE_SD = 0.7                    # SD of per-state coverage offset (lists C,D)
GAMMA_AC = 0.8                    # residual dependence: list C logit += GAMMA_AC * A
DEFAULT_SEED = 20260000           # replaced by the selected seed before release


def num(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else np.nan
    except (ValueError, TypeError):
        return np.nan


def load_universe(raw_csv):
    raw = list(csv.DictReader(open(raw_csv, newline="", encoding="utf-8")))
    keep = []
    for r in raw:
        off = int(r["t_offshore"] or 0)
        retro = int(r["t_retrofit"] or 0)
        yr = num(r["p_year"])
        if off == 0 and retro == 0 and np.isfinite(yr) and 1998 <= yr <= 2024:
            keep.append(r)
    return keep


def covariates(rows):
    year = np.array([num(r["p_year"]) for r in rows])
    pcap = np.array([num(r["p_cap"]) for r in rows])
    ptnum = np.array([num(r["p_tnum"]) for r in rows])
    med = np.nanmedian(pcap)
    pcap_f = np.where(np.isfinite(pcap), pcap, med)
    yr = (year - 2013.0) / 8.0
    sz = np.log10(pcap_f + 1.0) - np.log10(med + 1.0)
    tn = (ptnum - 100.0) / 150.0
    states = np.array([r["t_state"] for r in rows])
    return yr, sz, tn, states, year, ptnum


def simulate(rows, seed):
    yr, sz, tn, states, year, ptnum = covariates(rows)
    n = len(rows)
    rng = np.random.default_rng(seed)
    soff = {s: rng.normal(0, STATE_SD) for s in sorted(set(states.tolist()))}
    svec = np.array([soff[s] for s in states])

    def bern(logit):
        return rng.random(n) < 1.0 / (1.0 + np.exp(-logit))

    A = bern(BASE[0] + 1.6 * yr + 0.5 * sz)
    B = bern(BASE[1] + 1.5 * sz + 0.8 * yr + 0.4 * tn)
    C = bern(BASE[2] + 1.2 * yr + svec + GAMMA_AC * A.astype(float))
    D = bern(BASE[3] + 1.0 * sz + 0.7 * tn + 0.6 * svec)
    return np.vstack([A, B, C, D]), year, ptnum, states


def truths(year, ptnum, states):
    return [
        ("total", int(len(year))),
        ("texas", int(np.sum(states == "TX"))),
        ("california", int(np.sum(states == "CA"))),
        ("legacy", int(np.sum(year <= 2004))),
        ("modern", int(np.sum(year >= 2018))),
        ("iowa", int(np.sum(states == "IA"))),
        ("big_project", int(np.sum(ptnum >= 200))),
    ]


def cell(v):
    return "" if (isinstance(v, float) and not math.isfinite(v)) else v


def write_captures(path, rows, cap_mat, seed):
    A, B, C, D = cap_mat
    capt = cap_mat.any(axis=0)
    order = np.where(capt)[0]
    rng = np.random.default_rng(1000 + seed)
    rng.shuffle(order)
    cols = ["unit_id", "faa_obstruction", "grid_interconnect", "imagery_survey",
            "state_permit", "state", "county", "commissioned_year", "project_mw",
            "project_n_turbines", "capacity_kw", "hub_height_m", "rotor_diameter_m",
            "total_height_m", "manufacturer"]
    with open(path, "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(cols)
        for uid, i in enumerate(order, 1):
            r = rows[i]
            wr.writerow([
                uid, int(A[i]), int(B[i]), int(C[i]), int(D[i]),
                r["t_state"], r["t_county"], int(num(r["p_year"])),
                cell(num(r["p_cap"])), int(num(r["p_tnum"])),
                cell(num(r["t_cap"])), cell(num(r["t_hh"])), cell(num(r["t_rd"])),
                cell(num(r["t_ttlh"])), r["t_manu"],
            ])
    return int(capt.sum())


def main():
    raw_csv = sys.argv[1]
    out_root = sys.argv[2]
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else DEFAULT_SEED
    rows = load_universe(raw_csv)
    cap_mat, year, ptnum, states = simulate(rows, seed)
    data_dir = os.path.join(out_root, "environment", "data")
    os.makedirs(data_dir, exist_ok=True)
    union = write_captures(os.path.join(data_dir, "captures.csv"), rows, cap_mat, seed)
    tru = truths(year, ptnum, states)
    tests_dir = os.path.join(out_root, "tests")
    os.makedirs(tests_dir, exist_ok=True)
    with open(os.path.join(tests_dir, "population_values.csv"), "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["quantity", "population_value"])
        for k, v in tru:
            wr.writerow([k, v])
    print(f"seed={seed}  N={len(rows)}  captured={union} ({100*union/len(rows):.1f}%)")
    print("population truths:", dict(tru))


if __name__ == "__main__":
    main()
