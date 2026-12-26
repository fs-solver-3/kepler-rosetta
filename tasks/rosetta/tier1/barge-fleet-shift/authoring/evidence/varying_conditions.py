"""Would the reference rates differ if ground and sea kept varying around the same averages?

    python3 varying_conditions.py <folder with the records> <key json>

The task asks for the rate with the ground and the sea effect held at their log averages. Here every copy of a site gets
its own weekly ground series and daily sea series, drawn like those of the records. The time per load is regressed on the
two averages that each copy happened to meet and read off at the averages of the log.
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "provenance"))
from generate import sites

folder, key = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text())
with open(folder / "sea_state.csv") as f:
    log_rough = float(np.mean([max(float(r["wave_height_m"]) - 0.5, 0) for r in csv.DictReader(f)]))
with open(folder / "cases.csv") as f:
    cases = list(csv.DictReader(f))
COPIES, SETTLE, LOADS = 500, 1500, 4500
S = dict(zip("ABCDEF", sites()))
worst = 0
for i, c in enumerate(cases):
    s, n, g, row = S[c["site"]], int(c["barges"]), np.random.default_rng(700 + i), np.arange(COPIES)
    days = int((SETTLE + LOADS) * 170 / 1440) + 50
    x, u = np.zeros((days, COPIES)), np.zeros((days // 7 + 2, COPIES))
    x[0], u[0] = g.normal(0, 1, COPIES), g.normal(0, 0.09 / np.sqrt(1 - 0.75 ** 2), COPIES)
    for d in range(1, days):
        x[d] = 0.8 * x[d - 1] + g.normal(0, 0.6, COPIES)
    for k in range(1, len(u)):
        u[k] = 0.75 * u[k - 1] + g.normal(0, 0.09, COPIES)
    rough = np.maximum(np.round(np.exp(0.35 * x - 0.3), 1) - 0.5, 0)
    ground = np.exp(u - 0.09 ** 2 / (1 - 0.75 ** 2) / 2)  # stationary average one
    due, waits = g.uniform(0, 300, (COPIES, n)), np.zeros((COPIES, n))
    free, account, sg = np.zeros(COPIES), np.zeros(COPIES), np.sqrt(np.log1p(s["cvc"] ** 2))
    for k in range(SETTLE + LOADS):
        if k == SETTLE:
            t0 = free.copy()
        b = due.argmin(1)
        a = due[row, b]
        account = np.maximum(account - np.maximum(a - free, 0), 0)
        done = s["r"] * account
        ready = np.maximum(a, free)
        load = g.gamma(s["cvL"] ** -2, s["cvL"] ** 2, COPIES) * s["L"] * ground[(free // 10080).astype(int), row]
        free = ready + done + s["c"] * np.exp(g.normal(0, sg, COPIES) - sg ** 2 / 2) + load
        account += s["w"] * g.gamma(9, 1 / 9, COPIES) - done
        waits[row, b] += s["lam"] * (ready - a + done - waits[row, b])
        sea = 1 + 0.10 * rough[(free // 1440).astype(int), row]
        due[row, b] = free + (s["T"] + np.minimum(s["phi"] * waits[row, b], s["cap"] * s["T"])) * sea * g.gamma(100, 0.01, COPIES) + s["d"]
    met = np.array([[ground[int(p // 10080):int(q // 10080) + 1, j].mean(), rough[int(p // 1440):int(q // 1440) + 1, j].mean()] for j, (p, q) in enumerate(zip(t0, free))])
    A = np.c_[np.ones(COPIES), met - [1, log_rough]]
    y = (free - t0) / LOADS
    beta, *_ = np.linalg.lstsq(A, y, rcond=None)
    se = np.sqrt(np.sum((y - A @ beta) ** 2) / (COPIES - 3) * np.linalg.inv(A.T @ A)[0, 0]) / beta[0]
    diff = 10080 / beta[0] / key[c["case"]] - 1
    worst = max(worst, abs(diff))
    print(f"{c['case']} {c['site']}{n:>3}  varying {10080 / beta[0]:8.3f} (standard error {se:.2%})  key {key[c['case']]:8.3f}  difference {diff:+.2%}", flush=True)
print(f"largest difference {worst:.2%}")
