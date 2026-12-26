"""Reference rates for the eighteen cases: the law of generate.py with the ground and the sea effect at their log averages.

    python3 truth.py <folder with the records> <output json> [replicates]

Many independent copies of every site run side by side in arrays. Each copy is settled for 2,500 loads and then timed
over 3,500 loads. The rate is total loads over total time; its standard error comes from the spread between copies.
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np

from generate import SITES, WEEK, rough, sites


def rates(S, fleets, mean_rough, copies=400, settle=2500, loads=3500, seed=1):
    """S and fleets are parallel lists, one entry per case. Returns rates and standard errors in loads per week."""
    g = np.random.default_rng(seed)
    p = {k: np.repeat([float(s[k]) for s in S], copies) for k in ("L", "cvL", "c", "cvc", "T", "cvT", "d", "phi", "cap", "lam", "w", "r")}
    n = np.repeat(fleets, copies)
    R, m = len(n), max(fleets)
    row = np.arange(R)
    due = np.where(np.arange(m)[None, :] < n[:, None], g.uniform(0, 300, (R, m)), np.inf)
    waits, free, account = np.zeros((R, m)), np.zeros(R), np.zeros(R)
    sg = np.sqrt(np.log1p(p["cvc"] ** 2))
    sea = 1 + 0.10 * mean_rough
    for k in range(settle + loads):
        if k == settle:
            t0 = free.copy()
        b = np.argmin(due, axis=1)
        a = due[row, b]
        account = np.maximum(account - np.maximum(a - free, 0), 0)
        done = p["r"] * account
        account -= done
        ready = np.maximum(a, free)
        free = (ready + done + p["c"] * np.exp(sg * g.standard_normal(R) - sg ** 2 / 2)
                + g.gamma(1 / p["cvL"] ** 2) * p["L"] * p["cvL"] ** 2)
        account += p["w"] * g.gamma(9, 1 / 9, R)
        waits[row, b] += p["lam"] * (ready - a + done - waits[row, b])
        trip = (p["T"] + np.minimum(p["phi"] * waits[row, b], p["cap"] * p["T"])) * sea
        due[row, b] = free + trip * g.gamma(1 / p["cvT"] ** 2) * p["cvT"] ** 2 + p["d"]
    span = (free - t0).reshape(len(S), copies)
    rate = loads / span.mean(1) * WEEK
    return rate, rate * span.std(1, ddof=1) / span.mean(1) / np.sqrt(copies)


def key(folder, copies=400):
    folder = Path(folder)
    with open(folder / "sea_state.csv", encoding="utf-8") as f:
        mean_rough = float(np.mean([rough(float(r["wave_height_m"])) for r in csv.DictReader(f)]))
    with open(folder / "cases.csv", encoding="utf-8") as f:
        cases = list(csv.DictReader(f))
    S = dict(zip(SITES, sites()))
    rate, se = rates([S[c["site"]] for c in cases], [int(c["barges"]) for c in cases], mean_rough, copies)
    return cases, mean_rough, rate, se


if __name__ == "__main__":
    cases, mean_rough, rate, se = key(sys.argv[1], int(sys.argv[3]) if len(sys.argv) > 3 else 400)
    Path(sys.argv[2]).write_text(json.dumps({c["case"]: round(float(x), 3) for c, x in zip(cases, rate)}, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"mean of max(wave height - 0.5 m, 0) over the log: {mean_rough:.4f} m")
    print("case     site barges  loads/week  standard error  relative")
    for c, x, e in zip(cases, rate, se):
        print(f"{c['case']}  {c['site']}    {c['barges']:>2}      {x:8.3f}      {e:.4f}         {e / x:.5%}")
    print(f"largest relative standard error {max(se / rate):.4%}")
