"""Synthetic interlaboratory-study generator for interlab-assigned-values.

Simulator: "ilsim" (this file), version 3.0, numpy only.

    python generate.py <task_dir> [seed]

With the default seed it rewrites the shipped inputs
    <task_dir>/environment/data/results.csv
    <task_dir>/environment/data/materials.csv
    <task_dir>/environment/data/labs.csv
    <task_dir>/environment/data/reference_values.csv
and the sealed answers
    <task_dir>/tests/truth.csv
With any other seed it writes the same five files under
    <task_dir>/authoring/evidence/replicates/seed_<seed>/
so the robustness of an analysis can be studied on fresh draws.

Data-generating process (multiplicative scale)
----------------------------------------------
replicate_ijk = mu_b(i) * exp(B_{j,r(i)} - k_j * native_i + m_ij + g_ij) * (1 + rsd_j * e_ijk)

  mu_b      true value of batch b, log-uniform on [0.2, 500] mg/kg; a test
            material (measurand) i is a portion of batch b(i), and about a
            quarter of the materials are repeats of a batch sent earlier
  B_{j,r}   calibration bias of laboratory j in round r: an offset redrawn
            from N(BIAS_MEAN, BIAS_SD^2) at each recalibration, plus a drift
            of rate_j per round since that recalibration
  k_j       recovery deficit on naturally incurred (native) materials: zero
            for total-dissolution (TD) laboratories, about KAPPA for
            solvent-extraction (SE) laboratories. Reference materials are
            spiked, and SE recovers a spike completely, so native_i = 0 there.
  m_ij      laboratory-by-material effect, N(0, TAU^2)
  g_ij      gross error, non-zero for a small fraction of results
  e_ijk     N(0, 1), k = 1..n_ij replicates

Each laboratory reports the mean and sample SD of its replicates. Reference
values exist for a few batches in the first rounds; those are never repeated.
"""
import csv
import sys
from pathlib import Path

import numpy as np

DEFAULT_SEED = 73519

N_LABS = 14
N_ROUNDS = 30
M_PER_ROUND = 36
P_LAB_IN_ROUND = 0.80
P_REPORT = 0.85
MIN_LABS_PER_ROUND = 8

BIAS_MEAN = 0.010
BIAS_SD = 0.030
RECAL_RATE = 2.2            # expected recalibrations per laboratory
MAX_RECAL_PER_ROUND = 2
TAU = 0.010
DRIFT_MEAN = -0.0012        # per round
DRIFT_SD = 0.0008
P_REPEAT = 0.25
N_SE_LABS = 8               # laboratories using solvent extraction
KAPPA = 0.030               # SE recovery deficit on native materials
KAPPA_SD = 0.003
RSD_RANGE = (0.006, 0.035)
P_BLUNDER = 0.015
P_UNIT_SLIP = 0.003
REF_ROUNDS = 6
REF_PER_ROUND = 8


def sig(x, n):
    return float(f"{x:.{n}g}")


def generate(seed):
    rng = np.random.default_rng(seed)
    lab_ids = [f"L{k:02d}" for k in rng.permutation(N_LABS) + 1]
    rsd = np.exp(rng.uniform(np.log(RSD_RANGE[0]), np.log(RSD_RANGE[1]), N_LABS))
    n_typ = rng.choice([2, 2, 3, 3, 4, 5, 6], N_LABS)
    is_se = rng.permutation(N_LABS) < N_SE_LABS
    kappa = np.where(is_se, rng.normal(KAPPA, KAPPA_SD, N_LABS), 0.0)
    rate = rng.normal(DRIFT_MEAN, DRIFT_SD, N_LABS)

    # ---- calibration bias paths ------------------------------------------
    bias = np.empty((N_LABS, N_ROUNDS))
    recal = np.zeros((N_LABS, N_ROUNDS), dtype=bool)
    per_round = np.zeros(N_ROUNDS, dtype=int)
    for j in rng.permutation(N_LABS):
        k = rng.poisson(RECAL_RATE)
        candidates = [r for r in rng.permutation(np.arange(1, N_ROUNDS))
                      if per_round[r] < MAX_RECAL_PER_ROUND]
        for r in candidates[:k]:
            recal[j, r] = True
            per_round[r] += 1
    for j in range(N_LABS):
        b, start = rng.normal(BIAS_MEAN, BIAS_SD), 0
        for r in range(N_ROUNDS):
            if recal[j, r]:
                b, start = rng.normal(BIAS_MEAN, BIAS_SD), r
            bias[j, r] = b + rate[j] * (r - start)

    # ---- batches, measurands and results ---------------------------------
    n_meas = N_ROUNDS * M_PER_ROUND
    meas_ids = [f"M{k:04d}" for k in rng.permutation(n_meas) + 1]
    batch_names = [f"B{k:04d}" for k in rng.permutation(n_meas) + 1]
    batch_mu, repeatable = [], []
    rows, truth, refs, materials = [], [], [], []
    i = 0
    for r in range(N_ROUNDS):
        while True:
            present = rng.random(N_LABS) < P_LAB_IN_ROUND
            if present.sum() >= MIN_LABS_PER_ROUND:
                break
        ref_slots = (set(rng.choice(M_PER_ROUND, REF_PER_ROUND, replace=False))
                     if r < REF_ROUNDS else set())
        earlier = list(repeatable)
        for slot in range(M_PER_ROUND):
            mid = meas_ids[i]
            if slot not in ref_slots and earlier and rng.random() < P_REPEAT:
                b = earlier.pop(int(rng.integers(len(earlier))))
            else:
                b = len(batch_mu)
                batch_mu.append(sig(np.exp(rng.uniform(np.log(0.2), np.log(500.0))), 5))
                if slot not in ref_slots:
                    repeatable.append(b)
            mu = batch_mu[b]
            materials.append((mid, r + 1, batch_names[b]))
            (refs if slot in ref_slots else truth).append((mid, r + 1, mu))
            for j in np.flatnonzero(present):
                if rng.random() > P_REPORT:
                    continue
                n = int(n_typ[j]) if rng.random() < 0.8 else int(rng.integers(2, 7))
                gross = 0.0
                u = rng.random()
                if u < P_UNIT_SLIP:
                    gross = np.log(10.0) * rng.choice([-1.0, 1.0])
                elif u < P_UNIT_SLIP + P_BLUNDER:
                    gross = rng.uniform(0.08, 0.35) * rng.choice([-1.0, 1.0])
                native = 0.0 if slot in ref_slots else 1.0
                centre = mu * np.exp(bias[j, r] - kappa[j] * native
                                     + rng.normal(0.0, TAU) + gross)
                reps = centre * (1.0 + rsd[j] * rng.standard_normal(n))
                rows.append((mid, r + 1, lab_ids[j], sig(reps.mean(), 6),
                             sig(reps.std(ddof=1), 3), n))
            i += 1
    # a material that no laboratory reported cannot be assigned a value
    reported = {row[0] for row in rows}
    truth = [t for t in truth if t[0] in reported]
    rows = [rows[k] for k in rng.permutation(len(rows))]
    materials = [materials[k] for k in rng.permutation(len(materials))]
    truth.sort()
    refs.sort()
    labs = sorted((lab_ids[j], "SE" if is_se[j] else "TD") for j in range(N_LABS))
    return rows, refs, truth, materials, labs


def write(task_dir, seed):
    task = Path(task_dir)
    rows, refs, truth, materials, labs = generate(seed)
    if seed == DEFAULT_SEED:
        data_dir, truth_dir = task / "environment" / "data", task / "tests"
    else:
        data_dir = truth_dir = (task / "authoring" / "evidence" / "replicates"
                                / f"seed_{seed}")
    data_dir.mkdir(parents=True, exist_ok=True)
    with open(data_dir / "results.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["measurand_id", "round", "lab_id", "mean_mg_per_kg",
                    "sd_mg_per_kg", "n_replicates"])
        w.writerows(rows)
    with open(data_dir / "reference_values.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["measurand_id", "round", "reference_value_mg_per_kg"])
        w.writerows(refs)
    with open(data_dir / "materials.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["measurand_id", "round", "batch_id"])
        w.writerows(materials)
    with open(data_dir / "labs.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["lab_id", "method"])
        w.writerows(labs)
    with open(truth_dir / "truth.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["measurand_id", "round", "true_value_mg_per_kg"])
        w.writerows(truth)
    return len(rows), len(refs), len(truth)


if __name__ == "__main__":
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_SEED
    print(write(sys.argv[1], seed))
