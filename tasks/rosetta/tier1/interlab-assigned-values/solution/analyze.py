"""Reference analysis: assigned values and 90% intervals for the ring-trial data.

Usage: python3 analyze.py <data_dir> <output_csv>

Model on the natural-log scale for the mean reported by laboratory j for a
material of batch b in round r:

    z = theta_b + off_{j,seg(r)} + rate_j * (rounds since recalibration)
        - kappa * [j uses solvent extraction and the material is native] + e

  theta_b   log true value of the batch (known for the reference batches;
            shared by every test material drawn from the batch)
  off, rate laboratory calibration bias: an offset that is constant between
            recalibrations plus a drift per round
  kappa     recovery deficit of solvent extraction on naturally incurred
            analyte. The reference materials are spiked and are recovered
            completely, so the references calibrate each laboratory but do
            not see this deficit; total dissolution is taken as unaffected.
  e         variance tau^2 + sigma_j^2 / n (sigma_j pooled per laboratory)

Steps
  1. Pool the reported relative SDs into one sigma_j per laboratory.
  2. Weighted least squares for theta, offsets, rates and kappa, anchored on
     the reference batches; gross errors rejected against bias-corrected
     batch medians.
  3. Greedy change-point search on each laboratory's residuals; refit after
     each accepted split.
  4. tau^2 from the median squared standardised residual.
  5. Var(theta_b) = 1/W_b + a_b' Cov(parameters) a_b; interval +-1.645 se.
"""
import csv
import sys
from pathlib import Path

import numpy as np

Q90 = 1.6448536269514722
CHI2_1_MEDIAN = 0.45493642311957283
SPLIT_THRESHOLD = 25.0      # score statistic needed to accept a change point
REJECT_AT = 4.0             # standardised distance treated as a gross error
MAX_SPLITS = 80


def load(data_dir):
    data_dir = Path(data_dir)
    with open(data_dir / "results.csv") as fh:
        rows = list(csv.DictReader(fh))
    with open(data_dir / "materials.csv") as fh:
        batch_of = {r["measurand_id"]: r["batch_id"] for r in csv.DictReader(fh)}
    with open(data_dir / "reference_values.csv") as fh:
        ref = {r["measurand_id"]: float(r["reference_value_mg_per_kg"])
               for r in csv.DictReader(fh)}
    with open(data_dir / "labs.csv") as fh:
        method = {r["lab_id"]: r["method"] for r in csv.DictReader(fh)}
    meas = sorted({r["measurand_id"] for r in rows})
    labs = sorted({r["lab_id"] for r in rows})
    batches = sorted({batch_of[m] for m in meas})
    bi = {b: k for k, b in enumerate(batches)}
    li = {l: k for k, l in enumerate(labs)}
    d = dict(
        meas=meas, labs=labs, batches=batches,
        meas_batch=np.array([bi[batch_of[m]] for m in meas]),
        meas_is_ref=np.array([m in ref for m in meas]),
        i=np.array([bi[batch_of[r["measurand_id"]]] for r in rows]),
        j=np.array([li[r["lab_id"]] for r in rows]),
        r=np.array([int(r["round"]) for r in rows]) - 1,
        y=np.array([float(r["mean_mg_per_kg"]) for r in rows]),
        s=np.array([float(r["sd_mg_per_kg"]) for r in rows]),
        n=np.array([int(r["n_replicates"]) for r in rows]),
    )
    d["z"] = np.log(d["y"])
    d["theta_ref"] = np.full(len(batches), np.nan)
    for m, v in ref.items():
        if batch_of[m] in bi:
            d["theta_ref"][bi[batch_of[m]]] = np.log(v)
    d["is_ref"] = ~np.isnan(d["theta_ref"])
    d["lab_is_se"] = np.array([method[l] == "SE" for l in labs])
    d["n_rounds"] = int(d["r"].max()) + 1
    return d


def unlink_batches(d):
    """Copy of the data in which every test material is its own batch."""
    with_meas = dict(d)
    # rows do not carry the measurand, so rebuild it from (batch, round)
    key = {}
    idx = np.empty(d["z"].size, dtype=int)
    for k, (b, r) in enumerate(zip(d["i"], d["r"])):
        idx[k] = key.setdefault((int(b), int(r)), len(key))
    with_meas["i"] = idx
    nb = len(key)
    theta_ref = np.full(nb, np.nan)
    for (b, r), k in key.items():
        theta_ref[k] = d["theta_ref"][b]
    with_meas["theta_ref"], with_meas["is_ref"] = theta_ref, ~np.isnan(theta_ref)
    with_meas["batches"] = list(range(nb))
    with_meas["_unlinked_key"] = key
    return with_meas


def group_median(values, idx, size, mask=None):
    """Median of values within each group; NaN for groups with no member."""
    if mask is not None:
        values, idx = values[mask], idx[mask]
    order = np.lexsort((values, idx))
    v, g = values[order], idx[order]
    start = np.searchsorted(g, np.arange(size))
    count = np.searchsorted(g, np.arange(size), side="right") - start
    lo = np.clip(start + (count - 1) // 2, 0, max(v.size - 1, 0))
    hi = np.clip(start + count // 2, 0, max(v.size - 1, 0))
    med = 0.5 * (v[lo] + v[hi]) if v.size else np.zeros(size)
    return np.where(count > 0, med, np.nan)


def repeatability(d):
    """Pooled relative repeatability variance of one replicate, per laboratory."""
    nu = d["n"] - 1
    rel = (d["s"] / d["y"]) ** 2
    nl = len(d["labs"])
    return np.bincount(d["j"], nu * rel, nl) / np.bincount(d["j"], nu, nl)


def design(d, cuts, use_drift=True, use_method=True):
    """Rows x parameters: segment offsets, lab drift rates, extraction deficit."""
    nl, N = len(d["labs"]), d["z"].size
    seg_of_row = np.empty(N, dtype=int)
    seg_lab, seg_start, seg_end = [], [], []
    for j in range(nl):
        starts = [0] + list(cuts[j])
        ends = list(cuts[j]) + [d["n_rounds"]]
        rows = np.flatnonzero(d["j"] == j)
        for a, b in zip(starts, ends):
            sel = rows[(d["r"][rows] >= a) & (d["r"][rows] < b)]
            seg_of_row[sel] = len(seg_lab)
            seg_lab.append(j)
            seg_start.append(a)
            seg_end.append(b)
    ns = len(seg_lab)
    A = np.zeros((N, ns + (nl if use_drift else 0) + (1 if use_method else 0)))
    A[np.arange(N), seg_of_row] = 1.0
    if use_drift:
        start_of_row = np.array(seg_start)[seg_of_row]
        A[np.arange(N), ns + d["j"]] = (d["r"] - start_of_row) / 10.0
    if use_method:
        A[:, -1] = -1.0 * (d["lab_is_se"][d["j"]] & ~d["is_ref_material"][d["i"]])
    return A, seg_of_row, seg_lab, seg_start, seg_end


def wls(d, A, v, keep):
    """Solve for the bias parameters with theta eliminated."""
    w = np.where(keep, 1.0 / v, 0.0)
    nb, n_par = len(d["batches"]), A.shape[1]
    free = ~d["is_ref"][d["i"]]
    W_i = np.bincount(d["i"], w, nb)
    W_safe = np.where(W_i > 0, W_i, np.inf)
    Abar = np.zeros((nb, n_par))
    np.add.at(Abar, d["i"], A * w[:, None])
    Abar /= W_safe[:, None]
    zbar = np.bincount(d["i"], w * d["z"], nb) / W_safe
    Xc = np.where(free[:, None], A - Abar[d["i"]], A)
    yc = np.where(free, d["z"] - zbar[d["i"]],
                  d["z"] - np.nan_to_num(d["theta_ref"])[d["i"]])
    XtW = (Xc * w[:, None]).T
    H = XtW @ Xc
    if not d["is_ref"].any():       # no anchors: fix the gauge at mean bias zero
        H = H + 1e8 * np.outer(A.mean(0), A.mean(0))
    cov = np.linalg.pinv(H)
    beta = cov @ (XtW @ yc)
    theta = zbar - Abar @ beta
    var_theta = 1.0 / W_safe + np.einsum("ip,pq,iq->i", Abar, cov, Abar)
    theta = np.where(d["is_ref"], d["theta_ref"], theta)
    resid = d["z"] - theta[d["i"]] - A @ beta
    lev = np.where(free, 1.0 - w / W_safe[d["i"]], 1.0)
    return beta, cov, theta, np.sqrt(var_theta), resid, np.clip(lev, 0.05, 1.0), Abar


def solve_tau2(resid, v_rep, lev, keep):
    def med(tau2):
        return np.median((resid ** 2 / ((v_rep + tau2) * lev))[keep])
    lo, hi = 0.0, 1.0
    if med(lo) <= CHI2_1_MEDIAN:
        return 0.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if med(mid) > CHI2_1_MEDIAN else (lo, mid)
    return 0.5 * (lo + hi)


def best_split(d, resid, v, keep, seg_of_row, seg_lab, seg_start, seg_end):
    """Largest two-sample score statistic over all within-segment splits."""
    w = np.where(keep, 1.0 / v, 0.0)
    best = (0.0, None, None)
    R = d["n_rounds"]
    for p, (j, a, b) in enumerate(zip(seg_lab, seg_start, seg_end)):
        rows = np.flatnonzero(seg_of_row == p)
        if rows.size == 0 or b - a < 2:
            continue
        sw = np.bincount(d["r"][rows], w[rows], R)[a:b]
        swr = np.bincount(d["r"][rows], (w * resid)[rows], R)[a:b]
        cw, cr = np.cumsum(sw), np.cumsum(swr)
        wl, wr = cw[:-1], cw[-1] - cw[:-1]
        ok = (wl > 0) & (wr > 0)
        if not ok.any():
            continue
        wl1, wr1 = np.where(ok, wl, 1.0), np.where(ok, wr, 1.0)
        diff = np.where(ok, cr[:-1] / wl1 - (cr[-1] - cr[:-1]) / wr1, 0.0)
        stat = np.where(ok, diff ** 2 / (1 / wl1 + 1 / wr1), 0.0)
        c = int(np.argmax(stat))
        if stat[c] > best[0]:
            best = (float(stat[c]), j, a + c + 1)
    return best


def analyse(d, detect_changes=True, use_references=True, use_drift=True,
            use_method=True, link_batches=True, log=None, variance="pooled",
            split_threshold=SPLIT_THRESHOLD, reject_at=REJECT_AT):
    """variance="residual" ignores the reported SDs and gives each laboratory
    one total variance from the robust spread of its own residuals."""
    if not link_batches:
        d = unlink_batches(d)
    d = dict(d, is_ref_material=d["is_ref"].copy())
    if not use_references:
        d["is_ref"] = np.zeros_like(d["is_ref"])
    nb = len(d["batches"])
    hard = np.abs(d["z"] - group_median(d["z"], d["i"], nb)[d["i"]]) < 1.0
    v_rep = repeatability(d)[d["j"]] / d["n"]
    if variance == "residual":
        v_rep = np.full(d["z"].size, 0.015 ** 2)
    cuts = [[] for _ in d["labs"]]
    tau2 = 0.01 ** 2
    for it in range(MAX_SPLITS + 1):
        A, seg_of_row, seg_lab, seg_start, seg_end = design(d, cuts, use_drift, use_method)
        keep = hard.copy()
        for _ in range(6):
            v = v_rep + tau2
            beta, cov, theta, se, resid, lev, Abar = wls(d, A, v, keep)
            adj = d["z"] - A @ beta
            centre = group_median(adj, d["i"], nb, hard)
            centre = np.where(d["is_ref"], d["theta_ref"], centre)
            keep = hard & (np.abs(adj - centre[d["i"]]) < reject_at * np.sqrt(v))
            empty = np.bincount(d["i"], keep, nb) == 0
            keep |= hard & empty[d["i"]]
            if variance == "residual":
                u2 = resid ** 2 / lev
                lab_var = np.array([np.median(u2[keep & (d["j"] == j)])
                                    for j in range(len(d["labs"]))]) / CHI2_1_MEDIAN
                v_rep, tau2 = lab_var[d["j"]], 0.0
            else:
                tau2 = solve_tau2(resid, v_rep, lev, keep)
        if not detect_changes or it == MAX_SPLITS:
            break
        stat, j, c = best_split(d, resid, v, keep, seg_of_row, seg_lab,
                                seg_start, seg_end)
        if stat < split_threshold:
            break
        cuts[j] = sorted(cuts[j] + [c])
        if log:
            log(f"split lab {d['labs'][j]} at round {c + 1} (stat {stat:.0f})")
    if not use_references:
        theta = theta + np.average((A @ beta)[keep], weights=(1 / v)[keep])
    ns, nl = len(seg_lab), len(d["labs"])
    return dict(theta=theta, se=se, tau=float(np.sqrt(tau2)), cuts=cuts,
                n_rejected=int((~keep).sum()), data=d,
                rate=beta[ns:ns + nl] / 10.0 if use_drift else None,
                kappa=float(beta[-1]) if use_method else None,
                kappa_se=float(np.sqrt(cov[-1, -1])) if use_method else None)


def per_measurand(d, out):
    """Map batch estimates back to the test materials that need a value."""
    dd = out["data"]
    if "_unlinked_key" in dd:
        key = dd["_unlinked_key"]
        rnd = {}
        for b, r in zip(d["i"], d["r"]):
            rnd.setdefault(int(b), set()).add(int(r))
        raise ValueError("unlinked analyses are mapped by the caller")
    return [(m, out["theta"][b], out["se"][b])
            for m, b, ref in zip(d["meas"], d["meas_batch"], d["meas_is_ref"]) if not ref]


def write_output(path, triples, shift=0.0):
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["measurand_id", "value_mg_per_kg", "lower_mg_per_kg",
                    "upper_mg_per_kg"])
        for m, theta, se in triples:
            theta = theta + shift
            w.writerow([m, f"{np.exp(theta):.6g}", f"{np.exp(theta - Q90 * se):.6g}",
                        f"{np.exp(theta + Q90 * se):.6g}"])


if __name__ == "__main__":
    data = load(sys.argv[1])
    result = analyse(data, log=print)
    write_output(sys.argv[2], per_measurand(data, result))
    print(f"tau = {result['tau']:.4f}, rejected results = {result['n_rejected']}, "
          f"change points = {sum(len(c) for c in result['cuts'])}")
    print(f"extraction deficit kappa = {result['kappa']:.4f} +- {result['kappa_se']:.4f}")
    print("drift per round:", " ".join(f"{x:+.4f}" for x in result["rate"]))
