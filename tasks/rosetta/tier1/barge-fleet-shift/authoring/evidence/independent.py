"""A second correct analysis, written apart from solution/solve.py and sharing no code with it.

    TASK_APP=<workspace> python3 independent.py        reads data/, writes forecast.json

What differs from the reference:
  trip time   free response to the barge's waits 1-4, 5-12, 13-25 and 26-45 trips back, fitted per site, no common memory;
              the forecast uses the plain mean of the last 20 waits
  put-off work   release K B^p with a free exponent, fitted by a loss over seven quantiles with a simplex search
  simulation  one event at a time with a heap and Python's own random numbers
"""
import csv
import heapq
import json
import math
import os
import random
from collections import defaultdict, deque
from pathlib import Path
from statistics import fmean, pstdev

import numpy as np
from scipy.optimize import minimize

HOME = Path(os.environ.get("TASK_APP", "/app"))
LEVELS = (.1, .2, .3, .4, .5, .6, .7)


def rows(name):
    with open(HOME / "data" / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def quantile_loss(z):
    z = np.sort(z)
    n, total, run, loss = len(z), z.sum(), np.cumsum(z), 0.0
    for q in LEVELS:
        k = min(int(q * n), n - 1)
        loss += q * (total - run[k] - z[k] * (n - k - 1)) + (1 - q) * (z[k] * (k + 1) - run[k])
    return loss


def put_off(gaps, y):
    """(ordinary pause, work per load, K, p) or None when the log does not support any put-off work."""
    def paid(w, K, p):
        B, out = 0.0, []
        for g in gaps:
            B = max(B + w - g, 0.0)
            e = min(B, K * B ** p) if B > 0 else 0.0
            out.append(e)
            B -= e
        return np.array(out)

    def natural(q):
        return math.exp(min(q[0], 4)), math.exp(min(q[1], 0)), .5 + 1.5 / (1 + math.exp(-max(min(q[2], 30), -30)))

    def loss(q):
        return quantile_loss(y - paid(*natural(q)))

    tries = [minimize(loss, [math.log(w), math.log(K), -.7], method="Nelder-Mead", options=dict(maxiter=60, xatol=.02, fatol=.5))
             for w in (5, 14) for K in (.08, .25)]
    best = minimize(loss, min(tries, key=lambda t: t.fun).x, method="Nelder-Mead", options=dict(maxiter=160, xatol=.005, fatol=.05))
    if len(y) * math.log(quantile_loss(y) / best.fun) < 40:
        return None
    w, K, p = natural(best.x)
    return float((y - paid(w, K, p)).mean()), w, K, p


def study(site, log, rough):
    ends, last_end, waits, trips = {}, None, defaultdict(list), []
    gaps, pauses, loads, raw = [], [], [], []
    for r in log:
        a, st, en = (int(r[k]) for k in ("alongside_min", "loading_start_min", "loading_end_min"))
        ready = a if last_end is None else max(a, last_end)
        gaps.append(0 if last_end is None else max(a - last_end, 0))
        pauses.append(st - ready)
        loads.append(en - st)
        raw.append((r["barge"], a, st, en))
        last_end = en
    usual = fmean(pauses)
    for barge, a, st, en in raw:
        if barge in ends:
            trips.append((ends[barge][0], a - ends[barge][1], ends[barge][2]))
        waits[barge].append(max(st - a - usual, 0))
        h = waits[barge]
        past = None
        if len(h) >= 45:
            past = (fmean(h[-4:]), fmean(h[-12:-4]), fmean(h[-25:-12]), fmean(h[-45:-25]))
        ends[barge] = (past, en, rough[min(en // 1440, len(rough) - 1)])
    use = [(p, t, h) for p, t, h in trips if p is not None]
    X = np.c_[np.ones(len(use)), np.array([p for p, _, _ in use])]
    t, h, k = np.array([u[1] for u in use], float), np.array([u[2] for u in use]), 0.1
    for _ in range(8):
        beta = np.linalg.lstsq(X, t / (1 + k * h), rcond=None)[0]
        m = X @ beta
        k = float(np.sum(h * m * (t - m)) / np.sum((h * m) ** 2))
    out = dict(barges=len(ends), load=fmean(loads), load_cv=pstdev(loads) / fmean(loads), pause=usual, pause_cv=min(max(pstdev(pauses) / usual, .2), 1.5),
               trip=float(beta[0]) * (1 + k * fmean(rough)) - 9, slower=max(float(beta[1:].sum()), 0.0), work=None)
    if sum(g > 0 for g in gaps) > 0.1 * len(gaps):
        fit = put_off(gaps[1:], np.array(pauses[1:], float))
        if fit:
            out.update(pause=fit[0], work=fit[1:])
    return out


def forecast(s, n, loads=200000, settle=6000, seed=5):
    rnd = random.Random(seed)
    sg = math.sqrt(math.log1p(s["pause_cv"] ** 2))
    shape = s["load_cv"] ** -2
    queue, free, B = [(40.0 * b, b) for b in range(n)], 0.0, 0.0
    seen = [deque([0.0] * 20, maxlen=20) for _ in range(n)]
    total = [0.0] * n
    for k in range(settle + loads):
        if k == settle:
            begin = free
        a, b = heapq.heappop(queue)
        extra = 0.0
        if s["work"]:
            w, K, p = s["work"]
            B = max(B - max(a - free, 0.0), 0.0)
            extra = min(B, K * B ** p) if B > 0 else 0.0
            B += w - extra
        ready = max(a, free)
        wait = ready - a + extra
        total[b] += wait - seen[b][0]
        seen[b].append(wait)
        free = ready + extra + s["pause"] * math.exp(rnd.gauss(0, sg) - sg * sg / 2) + rnd.gammavariate(shape, s["load"] / shape)
        trip = s["trip"] + min(s["slower"] * total[b] / 20, 0.8 * s["trip"])
        heapq.heappush(queue, (free + trip * rnd.gammavariate(100, 0.01) + 9, b))
    return loads / (free - begin) * 10080


if __name__ == "__main__":
    by_site = defaultdict(list)
    for r in rows("trip_log.csv"):
        by_site[r["site"]].append(r)
    rough = [max(float(r["wave_height_m"]) - 0.5, 0) for r in rows("sea_state.csv")]
    found = {s: study(s, sorted(log, key=lambda r: int(r["loading_end_min"])), rough) for s, log in by_site.items()}
    answer = {c["case"]: round(forecast(found[c["site"]], int(c["barges"])), 2) for c in rows("cases.csv")}
    (HOME / "forecast.json").write_text(json.dumps(answer, indent=1) + "\n", encoding="utf-8")
