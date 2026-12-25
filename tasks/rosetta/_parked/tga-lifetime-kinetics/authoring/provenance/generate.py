"""Synthetic thermogravimetry generator for the tga-lifetime-kinetics task.

Simulator: "tgasim" (this file), version 1.0, numpy + scipy.integrate.solve_ivp.
Run from anywhere:

    python generate.py <task_dir>

It rewrites <task_dir>/environment/data/ (agent inputs) and
<task_dir>/tests/truth.json (sealed answers). Everything is deterministic
given SEED.

Physical model
--------------
Furnace program      T_f(t) = T0 + beta * t
Sample temperature   C(t) dT_s/dt = K (T_f - T_s),  C = C_pan + m_s(t) * cp
Thermocouple reading T_read = T_f - c0   (c0: single-point firmware offset,
                     set with a 10 mg nickel standard at 10 K/min)
Sample mass          m_s = m_dry * [w_res + w1 (1 - a1) + w2 (1 - a2)]
                           + m_water (1 - aw)
  moisture           daw/dt = Aw exp(-Ew/RT) (1 - aw)
  step 1             da1/dt = A1 exp(-E1/RT) (1 - a1)^n1
  step 2             da2/dt = A2 exp(-E2/RT) (1 - a2)^n2 (1 + Kc a2)
Balance reading      m_read = m_s + B(T_f) + drift * t + noise
  buoyancy           B(T) = B0 * (1 - T0/T)   (tared at T0)
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

SEED = 20261224
R = 8.314462618

# ---- kinetics (the hidden truth) -------------------------------------------
KIN = dict(
    w1=0.062, A1=1.35e10, E1=126.0e3, n1=1.35,
    w2=0.901, A2=2.6e13, E2=204.0e3, n2=1.15, Kc=9.0,
    w_res=0.037,
    Aw=2.0e5, Ew=50.0e3,
)

# ---- instrument -------------------------------------------------------------
T0_C = 30.0
T_END_C = 600.0
C_PAN = 0.0085          # J/K, platinum pan + stirrup
K_HT = 7.0e-4           # W/K, furnace-to-pan conductance
CP_SAMPLE = 1.9e-3      # J/(mg K), resin and its residue
NI_CAL_MASS = 10.0      # mg
NI_CAL_CP = 0.58e-3     # J/(mg K)
BETA_CAL = 10.0 / 60.0  # K/s
C0 = BETA_CAL * (C_PAN + NI_CAL_MASS * NI_CAL_CP) / K_HT   # firmware offset, K
B0 = 0.069              # mg, buoyancy scale
DT_K = 0.25             # logging interval expressed in programme kelvin

STANDARDS = [  # name, certified Curie temperature (C), cp J/(g K)
    ("Alumel", 152.6, 0.50),
    ("Nickel", 358.2, 0.58),
    ("Perkalloy", 596.0, 0.55),
]

# (heating rate K/min, dry mass mg, moisture fraction of dry mass)
RUN_PLAN = [
    (1.0, 7.9, 0.012),
    (2.0, 3.1, 0.021),
    (5.0, 5.6, 0.009),
    (5.0, 9.4, 0.017),
    (10.0, 4.2, 0.024),
    (10.0, 8.3, 0.011),
    (20.0, 2.8, 0.015),
    (20.0, 8.8, 0.019),
]
BLANK_RATES = [2.0, 10.0, 20.0]

# case_id, isothermal temperature (C), mass loss (% of dry mass)
CASES = [
    ("C1", 130.0, 2.0),
    ("C2", 160.0, 2.0),
    ("C3", 200.0, 4.0),
    ("C4", 280.0, 20.0),
    ("C5", 310.0, 20.0),
    ("C6", 310.0, 50.0),
]


def rates(T, aw, a1, a2, k=KIN):
    inv = 1.0 / (R * T)
    daw = k["Aw"] * np.exp(-k["Ew"] * inv) * max(1.0 - aw, 0.0)
    da1 = k["A1"] * np.exp(-k["E1"] * inv) * max(1.0 - a1, 0.0) ** k["n1"]
    da2 = (k["A2"] * np.exp(-k["E2"] * inv) * max(1.0 - a2, 0.0) ** k["n2"]
           * (1.0 + k["Kc"] * a2))
    return daw, da1, da2


def sample_mass(m_dry, m_w, aw, a1, a2, k=KIN):
    return (m_dry * (k["w_res"] + k["w1"] * (1 - a1) + k["w2"] * (1 - a2))
            + m_w * (1 - aw))


def simulate_run(beta_kmin, m_dry, x_w):
    beta = beta_kmin / 60.0
    T0 = T0_C + 273.15
    m_w = m_dry * x_w
    t_end = (T_END_C - T0_C) / beta
    t_out = np.arange(0.0, t_end + 1e-9, DT_K / beta)

    def rhs(t, y):
        Ts, aw, a1, a2 = y
        Tf = T0 + beta * t
        m = sample_mass(m_dry, m_w, aw, a1, a2)
        C = C_PAN + m * CP_SAMPLE
        daw, da1, da2 = rates(Ts, aw, a1, a2)
        return [K_HT * (Tf - Ts) / C, daw, da1, da2]

    sol = solve_ivp(rhs, (0.0, t_end), [T0, 0.0, 0.0, 0.0], method="LSODA",
                    t_eval=t_out, rtol=1e-10, atol=1e-12)
    Ts, aw, a1, a2 = sol.y
    m = sample_mass(m_dry, m_w, aw, a1, a2)
    Tf = T0 + beta * t_out
    return t_out, Tf, Ts, m


def balance_artifacts(t, Tf, rng):
    T0 = T0_C + 273.15
    b0 = B0 * (1.0 + 0.02 * rng.standard_normal())
    drift = 1.0e-3 / 3600.0 * rng.standard_normal()       # mg/s (sd 1 ug/h)
    white = 0.4e-3 * rng.standard_normal(t.size)
    ar = np.empty(t.size)
    e = 0.3e-3 * rng.standard_normal(t.size)
    phi = 0.98
    ar[0] = e[0]
    for i in range(1, t.size):
        ar[i] = phi * ar[i - 1] + np.sqrt(1 - phi ** 2) * e[i]
    return b0 * (1.0 - T0 / Tf) + drift * t + white + ar


def write_curve(path, t, T_read_C, m):
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["time_s", "temperature_C", "mass_mg"])
        for a, b, c in zip(t, T_read_C, m):
            w.writerow([f"{a:.1f}", f"{b:.2f}", f"{c:.4f}"])


def isothermal_time_h(T_C, loss_pct, k=KIN):
    """Hours for a dry specimen held at T_C to lose loss_pct of its dry mass."""
    T = T_C + 273.15
    target = loss_pct / 100.0

    def loss_at(t_end):
        sol = solve_ivp(lambda t, y: rates(T, 0.0, y[0], y[1], k)[1:],
                        (0.0, t_end), [0.0, 0.0], method="LSODA",
                        rtol=1e-11, atol=1e-14)
        a1, a2 = sol.y[:, -1]
        return k["w1"] * a1 + k["w2"] * a2 - target

    lo, hi = 1e-3, 1e3
    while loss_at(hi) < 0:
        hi *= 10.0
    return brentq(loss_at, lo, hi, xtol=1e-6, rtol=1e-10) / 3600.0


def main(task_dir):
    task = Path(task_dir)
    data = task / "environment" / "data"
    for sub in ("runs", "blanks", "calibration"):
        (data / sub).mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)

    # --- sample runs, shuffled so file order carries no information ----------
    order = rng.permutation(len(RUN_PLAN))
    rows = []
    for idx, plan_i in enumerate(order, start=1):
        beta, m_dry, x_w = RUN_PLAN[plan_i]
        t, Tf, Ts, m = simulate_run(beta, m_dry, x_w)
        m_read = m + balance_artifacts(t, Tf, rng)
        run_id = f"R{idx:02d}"
        write_curve(data / "runs" / f"{run_id}.csv", t, Tf - C0 - 273.15, m_read)
        rows.append([run_id, f"{beta:g}", f"{m_dry * (1 + x_w):.3f}"])
    with open(data / "runs.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["run_id", "heating_rate_K_per_min", "loaded_mass_mg"])
        w.writerows(rows)

    # --- blanks ---------------------------------------------------------------
    brows = []
    for idx, beta in enumerate(BLANK_RATES, start=1):
        b = beta / 60.0
        t = np.arange(0.0, (T_END_C - T0_C) / b + 1e-9, DT_K / b)
        Tf = T0_C + 273.15 + b * t
        blank_id = f"B{idx:02d}"
        write_curve(data / "blanks" / f"{blank_id}.csv", t, Tf - C0 - 273.15,
                    balance_artifacts(t, Tf, rng))
        brows.append([blank_id, f"{beta:g}"])
    with open(data / "blanks.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["blank_id", "heating_rate_K_per_min"])
        w.writerows(brows)

    # --- Curie-point checks -----------------------------------------------------
    crow = []
    for name, tc, cp in STANDARDS:
        for mass in (5.0, 15.0, 30.0):
            for beta in (2.0, 5.0, 10.0, 20.0):
                m = mass * (1 + 0.03 * rng.standard_normal())
                lag = beta / 60.0 * (C_PAN + m * cp * 1e-3) / K_HT
                obs = tc + lag - C0 + 0.25 * rng.standard_normal()
                crow.append([name, f"{tc:.1f}", f"{cp:.2f}", f"{m:.2f}",
                             f"{beta:g}", f"{obs:.2f}"])
    crow = [crow[i] for i in rng.permutation(len(crow))]
    with open(data / "calibration" / "curie_checks.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["standard", "certified_transition_C", "specific_heat_J_per_gK",
                    "standard_mass_mg", "heating_rate_K_per_min",
                    "indicated_transition_C"])
        w.writerows(crow)

    # --- prediction cases and sealed truth --------------------------------------
    with open(data / "cases.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["case_id", "temperature_C", "mass_loss_percent_of_dry_mass"])
        for cid, T_C, loss in CASES:
            w.writerow([cid, f"{T_C:g}", f"{loss:g}"])
    truth = {cid: {"temperature_C": T_C, "loss_pct": loss,
                   "time_h": isothermal_time_h(T_C, loss)}
             for cid, T_C, loss in CASES}
    (task / "tests").mkdir(exist_ok=True)
    (task / "tests" / "truth.json").write_text(json.dumps(truth, indent=2) + "\n")
    for cid, v in truth.items():
        print(cid, v)


if __name__ == "__main__":
    main(sys.argv[1])
