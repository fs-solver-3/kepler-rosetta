"""Reference analysis: isothermal mass-loss times from multi-rate TGA.

Usage: python3 analyze.py <data_dir> <predictions_csv>

Pipeline
  1. Temperature: regress the Curie-point checks to get the offset and the
     heat-capacity dependent lag, then convert every indicated temperature
     to a sample temperature using the instantaneous sample mass.
  2. Balance: pool the empty-pan runs into one buoyancy curve and subtract it.
  3. Kinetics: global least-squares fit of all runs with two independent
     mass-loss steps plus an inert residue. Step 1 is n-th order; step 2 is
     n-th order with autocatalysis. One dry-mass scale per run.
  4. Prediction: integrate the fitted model isothermally for each case.

The option flags exist so that the same code can be rerun with one
ingredient removed (see authoring/evidence and solution/controls).
"""
import csv
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import brentq, least_squares

R = 8.314462618
CP_SAMPLE = 1.9e-3      # J/(mg K), from /app/docs/material_notes.md
T_FIT_MIN_C = 160.0     # moisture is gone above this sample temperature
TREF1, TREF2 = 530.0, 650.0

# alpha grid for tabulating g(alpha) = int_0^alpha da / f(a)
_U = np.concatenate([np.logspace(-9, -2, 400)[:-1], np.linspace(1e-2, 30.0, 4000)])
_ALPHA = -np.expm1(-_U)


def load_curve(path):
    d = np.loadtxt(path, delimiter=",", skiprows=1)
    return d[:, 0], d[:, 1], d[:, 2]


def load_all(data_dir):
    data_dir = Path(data_dir)
    runs = []
    with open(data_dir / "runs.csv") as fh:
        for row in csv.DictReader(fh):
            t, T, m = load_curve(data_dir / "runs" / f"{row['run_id']}.csv")
            runs.append(dict(id=row["run_id"], t=t, T_ind=T, m_raw=m,
                             beta=float(row["heating_rate_K_per_min"]) / 60.0))
    blanks = []
    with open(data_dir / "blanks.csv") as fh:
        for row in csv.DictReader(fh):
            blanks.append(load_curve(data_dir / "blanks" / f"{row['blank_id']}.csv"))
    cal = []
    with open(data_dir / "calibration" / "curie_checks.csv") as fh:
        for row in csv.DictReader(fh):
            cal.append([float(row["certified_transition_C"]),
                        float(row["specific_heat_J_per_gK"]) * 1e-3,
                        float(row["standard_mass_mg"]),
                        float(row["heating_rate_K_per_min"]) / 60.0,
                        float(row["indicated_transition_C"])])
    cases = []
    with open(data_dir / "cases.csv") as fh:
        for row in csv.DictReader(fh):
            cases.append((row["case_id"], float(row["temperature_C"]),
                          float(row["mass_loss_percent_of_dry_mass"])))
    return runs, blanks, np.array(cal), cases


def fit_lag(cal):
    """indicated - true = a + beta * (b + c * heat capacity of contents)."""
    Tc, cp, m, beta, Tobs = cal.T
    X = np.column_stack([np.ones_like(beta), beta, beta * m * cp])
    coef, *_ = np.linalg.lstsq(X, Tobs - Tc, rcond=None)
    return coef


def fit_blank(blanks):
    T = np.concatenate([b[1] for b in blanks])
    m = np.concatenate([b[2] for b in blanks])
    return np.polynomial.Polynomial.fit(T, m, 4)


def preprocess(runs, blanks, cal, use_lag=True, use_blank=True, mass_lag=True):
    a, b, c = fit_lag(cal) if use_lag else (0.0, 0.0, 0.0)
    blank = fit_blank(blanks) if use_blank else (lambda T: 0.0)
    for r in runs:
        r["m"] = r["m_raw"] - blank(r["T_ind"])
        heat_cap = r["m"] * CP_SAMPLE if mass_lag else np.mean(r["m"]) * 0 + 0.0
        r["Ts"] = r["T_ind"] - a - r["beta"] * (b + c * heat_cap) + 273.15
    return runs


# ---- conversion functions -----------------------------------------------------
def f_step1(alpha, p):
    return (1 - alpha) ** p["n1"]


def f_step2(alpha, p, model):
    if model == "cn":
        return (1 - alpha) ** p["n2"] * (1 + p["Kc"] * alpha)
    if model == "sb":
        return (1 - alpha) ** p["n2"] * (p["z"] + alpha) ** p["m"] / p["z"] ** p["m"]
    return (1 - alpha) ** p["n2"]


def alpha_of_theta(theta, f_vals):
    """Invert g(alpha) = theta for a tabulated f on the module alpha grid."""
    integrand = (1 - _ALPHA) / f_vals          # d alpha = (1 - alpha) du
    g = np.concatenate([[0.0], np.cumsum(0.5 * (integrand[1:] + integrand[:-1])
                                         * np.diff(_U))])
    g += _ALPHA[0] / f_vals[0]
    return np.interp(theta, g, _ALPHA, left=0.0, right=1.0)


def cumtheta(t, Ts, lnk_ref, E, Tref):
    k = np.exp(lnk_ref - E / R * (1.0 / Ts - 1.0 / Tref))
    return np.concatenate([[0.0], np.cumsum(0.5 * (k[1:] + k[:-1]) * np.diff(t))])


NAMES = {
    "cn": ["w1", "lnk1", "E1", "n1", "lnk2", "E2", "n2", "w_res", "Kc"],
    "sb": ["w1", "lnk1", "E1", "n1", "lnk2", "E2", "n2", "w_res", "m", "lnz"],
    "nth": ["w1", "lnk1", "E1", "n1", "lnk2", "E2", "n2", "w_res"],
    "single": ["lnk2", "E2", "n2", "w_res"],
}
BOUNDS = dict(w1=(0.0, 0.5), lnk1=(-14, 2), E1=(40e3, 300e3), n1=(0.3, 4.0),
              lnk2=(-14, 2), E2=(60e3, 400e3), n2=(0.3, 4.0), w_res=(0.0, 0.3),
              Kc=(0.0, 300.0), m=(0.05, 2.0), lnz=(-12.0, 0.0))
SCALE = dict(w1=0.02, lnk1=0.5, E1=1e4, n1=0.2, lnk2=0.5, E2=1e4, n2=0.2,
             w_res=0.01, Kc=3.0, m=0.2, lnz=1.0)


def unpack(x, model):
    p = dict(zip(NAMES[model], x))
    if "lnz" in p:
        p["z"] = np.exp(p["lnz"])
    if model == "single":
        p.update(w1=0.0, lnk1=-10.0, E1=100e3, n1=1.0)
    return p


def fractions(p, model, t, Ts):
    a1 = alpha_of_theta(cumtheta(t, Ts, p["lnk1"], p["E1"], TREF1), f_step1(_ALPHA, p))
    a2 = alpha_of_theta(cumtheta(t, Ts, p["lnk2"], p["E2"], TREF2),
                        f_step2(_ALPHA, p, model))
    w2 = 1.0 - p["w1"] - p["w_res"]
    return p["w_res"] + p["w1"] * (1 - a1) + w2 * (1 - a2)


def residuals(x, model, runs):
    p = unpack(x, model)
    out = []
    for r in runs:
        F = fractions(p, model, r["t"], r["Ts"])
        sel = r["sel"]
        scale = np.dot(F[sel], r["m"][sel]) / np.dot(F[sel], F[sel])
        r["dry"] = scale
        out.append(r["m"][sel] / scale - F[sel])
    return np.concatenate(out)


def fit(runs, model="cn"):
    for r in runs:
        r["sel"] = r["Ts"] >= T_FIT_MIN_C + 273.15
    names = NAMES[model]
    lo = np.array([BOUNDS[n][0] for n in names])
    hi = np.array([BOUNDS[n][1] for n in names])
    sc = np.array([SCALE[n] for n in names])
    base = dict(w1=0.05, lnk1=-5.0, E1=130e3, n1=1.0, lnk2=-5.0, E2=200e3,
                n2=1.0, w_res=0.04, Kc=5.0, m=0.6, lnz=-4.0)
    best = None
    for e1, e2 in [(130e3, 200e3), (100e3, 160e3), (160e3, 250e3), (110e3, 230e3)]:
        start = dict(base, E1=e1, E2=e2)
        x0 = np.array([start[n] for n in names])
        res = least_squares(residuals, x0, bounds=(lo, hi), x_scale=sc,
                            args=(model, runs), method="trf", max_nfev=400)
        if best is None or res.cost < best.cost:
            best = res
    residuals(best.x, model, runs)       # leave the dry-mass scales in runs
    return unpack(best.x, model), best


def isothermal_time_h(p, model, T_C, loss_pct):
    T = T_C + 273.15
    k1 = np.exp(p["lnk1"] - p["E1"] / R * (1 / T - 1 / TREF1))
    k2 = np.exp(p["lnk2"] - p["E2"] / R * (1 / T - 1 / TREF2))
    f1, f2 = f_step1(_ALPHA, p), f_step2(_ALPHA, p, model)
    w2 = 1.0 - p["w1"] - p["w_res"]

    def loss(log_t):
        t = np.exp(log_t)
        a1 = alpha_of_theta(np.array([k1 * t]), f1)[0]
        a2 = alpha_of_theta(np.array([k2 * t]), f2)[0]
        return p["w1"] * a1 + w2 * a2 - loss_pct / 100.0

    return np.exp(brentq(loss, np.log(1e-6), np.log(1e16), xtol=1e-10)) / 3600.0


def run(data_dir, model="cn", **opts):
    runs, blanks, cal, cases = load_all(data_dir)
    runs = preprocess(runs, blanks, cal, **opts)
    p, res = fit(runs, model)
    preds = {cid: isothermal_time_h(p, model, T_C, loss) for cid, T_C, loss in cases}
    rms = float(np.sqrt(np.mean(res.fun ** 2)))
    return preds, p, rms


def write_predictions(path, preds):
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["case_id", "time_h"])
        for cid, v in preds.items():
            w.writerow([cid, f"{v:.6g}"])


if __name__ == "__main__":
    preds, p, rms = run(sys.argv[1])
    write_predictions(sys.argv[2], preds)
    print("fit rms (fraction of dry mass):", rms)
    for k, v in p.items():
        print(f"  {k} = {v:.6g}")
    for k, v in preds.items():
        print(f"  {k}: {v:.6g} h")
