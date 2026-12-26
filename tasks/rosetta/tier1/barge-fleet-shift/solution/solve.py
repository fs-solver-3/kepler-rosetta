"""Long-run loads per week at six dredging sites with another number of barges, from the trip log alone.

Reads $TASK_APP/data and writes $TASK_APP/forecast.json and $TASK_APP/METHODS.md (TASK_APP defaults to /app).

A fleet model with fixed trip and pause times reproduces today's output but not the output with another fleet, because
both times depend on how busy a site has been:
  1. a barge that has had to wait on its recent trips takes longer over the next one;
  2. work the dredger crew can put off is done while no barge is there. Without such gaps it piles up and lengthens the pauses.
Each dependence is estimated from the log, and the closed loop of barges is then simulated for every case.
"""
import csv
import json
import math
import os
from pathlib import Path

import numpy as np

APP = Path(os.environ.get("TASK_APP", "/app"))
WEEK = 10080.0
EMPTYING = 9.0
MEMORY = [1 / 3, 1 / 6, 1 / 10, 1 / 15, 1 / 22, 1 / 35]


def read():
    with open(APP / "data" / "trip_log.csv", encoding="utf-8") as f:
        log = list(csv.DictReader(f))
    with open(APP / "data" / "sea_state.csv", encoding="utf-8") as f:
        rough = np.array([max(float(r["wave_height_m"]) - 0.5, 0) for r in csv.DictReader(f)])
    with open(APP / "data" / "cases.csv", encoding="utf-8") as f:
        cases = list(csv.DictReader(f))
    return log, rough, cases


def measure(rows, rough):
    """Everything the log says about one site, in order of loading."""
    names = sorted({r["barge"] for r in rows})
    t = np.array([[names.index(r["barge"]), int(r["alongside_min"]), int(r["loading_start_min"]), int(r["loading_end_min"])] for r in rows], float)
    barge, alongside, start, end = t[np.argsort(t[:, 3], kind="stable")].T
    before = np.r_[np.nan, end[:-1]]
    gap = np.maximum(alongside - before, 0)
    gap[0] = 0
    pause = start - np.fmax(alongside, before)
    away = np.full(len(end), np.nan)  # stays unknown for the last trip of each barge
    for b in range(len(names)):
        i = np.where(barge == b)[0]
        away[i[:-1]] = alongside[i[1:]] - end[i[:-1]]
    day = np.minimum((end // 1440).astype(int), len(rough) - 1)
    return dict(barge=barge, n=len(names), gap=gap, pause=pause, load=end - start, away=away, rough=rough[day],
                wait=np.maximum(start - alongside - pause.mean(), 0))


def trip_fit(away, rough, X):
    """away = (1 + k rough) (X beta), by alternating least squares."""
    k = 0.1
    for _ in range(8):
        beta = np.linalg.lstsq(X, away / (1 + k * rough), rcond=None)[0]
        m = X @ beta
        k = np.sum(rough * m * (away - m)) / np.sum((rough * m) ** 2)
    return beta, k, away / ((1 + k * rough) * m)


def pace(D, trips=90):
    """Trip time against the running average of the barge's own waits, with one memory for all sites."""
    profile, fits = np.zeros(len(MEMORY)), []
    for d in D:
        H = np.full((len(d["wait"]), trips), np.nan)  # last waits of the barge, this trip first
        for b in range(d["n"]):
            i = np.where(d["barge"] == b)[0]
            for m in range(trips):
                H[i[m:], m] = d["wait"][i][:len(i) - m]
        ok = ~np.isnan(H).any(1) & np.isfinite(d["away"])
        here = []
        for j, q in enumerate(MEMORY):
            weight = (1 - q) ** np.arange(trips)
            X = np.c_[np.ones(ok.sum()), H[ok] @ (weight / weight.sum())]
            beta, k, resid = trip_fit(d["away"][ok], d["rough"][ok], X)
            here.append((beta[0], max(beta[1], 0.0), k))
            profile[j] += ok.sum() * math.log(resid.std())
        fits.append(here)
    best = int(np.argmin(profile))
    return [f[best] for f in fits], MEMORY[best]


def carried(gap, work, share):
    """Work done in each pause: an account grows by `work` per load, shrinks in gaps, and pays out a share per pause."""
    account, done = np.zeros(len(work)), np.zeros((len(gap), len(work)), np.float32)
    for k in range(1, len(gap)):
        account = np.maximum(account + work - gap[k], 0)
        done[k] = share * account
        account = account - done[k]
    return done[1:]


def upkeep(d):
    """Ordinary pause, work per load and share, by least absolute deviations on a grid that is refined once."""
    y = d["pause"][1:]

    def search(works, shares):
        W, R = [q.ravel() for q in np.meshgrid(works, shares, indexing="ij")]
        rest = y[:, None] - carried(d["gap"], W, R)
        loss = np.abs(rest - np.median(rest, 0)).sum(0)
        j = int(np.argmin(loss))
        return W[j], R[j], loss[j], rest[:, j].mean()

    plain = np.abs(y - np.median(y)).sum()
    w, r, *_ = search(np.arange(1, 26, 2.0), np.array([.04, .06, .09, .13, .19, .28, .4]))
    w, r, loss, c = search(np.maximum(w + np.arange(-1.5, 1.6, .5), .25), r * np.exp(np.linspace(-.3, .3, 7)))
    gain = len(y) * math.log(plain / loss)
    return (float(c), float(w), float(r), gain) if gain > 40 else (float(y.mean()), 0.0, 0.1, gain)


def simulate(P, fleets, copies=100, settle=2000, loads=3000, seed=11):
    """Loads per week in the long run. P and fleets are parallel lists, one entry per case."""
    g = np.random.default_rng(seed)
    p = {k: np.repeat([s[k] for s in P], copies) for k in P[0]}
    n = np.repeat(fleets, copies)
    R, row = len(n), np.arange(len(n))
    due = np.where(np.arange(max(fleets))[None, :] < n[:, None], g.uniform(0, 300, (R, max(fleets))), np.inf)
    waits, free, account = np.zeros_like(due), np.zeros(R), np.zeros(R)
    sg = np.sqrt(np.log1p(p["cv_pause"] ** 2))
    for k in range(settle + loads):
        if k == settle:
            t0 = free.copy()
        b = np.argmin(due, axis=1)
        a = due[row, b]
        account = np.maximum(account - np.maximum(a - free, 0), 0)
        done = p["share"] * account
        ready = np.maximum(a, free)
        free = ready + done + p["pause"] * np.exp(sg * g.standard_normal(R) - sg ** 2 / 2) + p["load"] * g.gamma(1 / p["cv_load"] ** 2) * p["cv_load"] ** 2
        account += p["work"] - done
        waits[row, b] += p["memory"] * (ready - a + done - waits[row, b])
        trip = p["trip"] + np.minimum(p["slower"] * waits[row, b], 0.8 * p["trip"])
        due[row, b] = free + trip * g.gamma(100, 0.01, R) + EMPTYING
    return loads / (free - t0).reshape(len(P), copies).mean(1) * WEEK


def main():
    log, rough, cases = read()
    names = sorted({r["site"] for r in log})
    D = [measure([r for r in log if r["site"] == s], rough) for s in names]
    trips, memory = pace(D)
    P, note = {}, []
    for s, d, (base, slower, k) in zip(names, D, trips):
        busy = np.mean(d["gap"] == 0)
        c, w, r, gain = (float(d["pause"].mean()), 0.0, 0.1, 0.0) if busy > 0.9 else upkeep(d)
        P[s] = dict(load=d["load"].mean(), cv_load=d["load"].std() / d["load"].mean(), pause=c, work=w, share=r,
                    cv_pause=float(np.clip(d["pause"].std() / d["pause"].mean(), 0.2, 1.5)),
                    trip=base * (1 + k * rough.mean()) - EMPTYING, slower=slower, memory=memory)
        note.append((s, d["n"], busy, d["pause"].mean(), P[s], np.nanmean(d["away"]) - EMPTYING))
    rate = simulate([P[c["site"]] for c in cases], [int(c["barges"]) for c in cases])
    (APP / "forecast.json").write_text(json.dumps({c["case"]: round(float(x), 2) for c, x in zip(cases, rate)}, indent=1) + "\n", encoding="utf-8")
    today = simulate([P[s] for s in names], [d["n"] for d in D])
    methods(note, memory, today, D)


def methods(note, memory, today, D):
    lines = ["# Methods", "",
             "**Method.** For each site I measured loading time, pause between two barges, gap in which the dredger had no barge, wait of each barge and time away. "
             "I then estimated two dependences on past busyness and simulated the loop of barges and dredger for each case.", "",
             f"1. Time away was regressed on the running average of the barge's own earlier waits, with a sea effect. One memory was fitted for all sites; the best of six values was {memory:.3f} per trip.",
             "2. At sites whose dredger often has no barge, the pause was fitted as an ordinary part plus work that is put off: it grows with every load, is worked off in gaps, and is done in part at each pause.",
             "3. 100 simulated copies per case were settled for 2,000 loads and timed over 3,000 loads. The sea effect and the loading time are held at their averages over the log.", "",
             "**Data.** `trip_log.csv` (all loads; the last trip of each barge has no return time and is left out of the trip fit), `sea_state.csv` and `cases.csv`. The records are synthetic, as their note says.", "",
             "**Results behind the claims.** Minutes unless stated; \"extra per wait\" is the added trip time per minute of average wait.", "",
             "| Site | Barges | Share of loads without a gap | Mean pause | Ordinary pause | Put-off work per load | Mean sailing time | Sailing time without waits | Extra per wait | Today, model / log |", "|---|---|---|---|---|---|---|---|---|---|"]
    for (s, n, busy, mean, p, away), x, d in zip(note, today, D):
        lines.append(f"| {s} | {n} | {busy:.2f} | {mean:.1f} | {p['pause']:.1f} | {p['work']:.1f} | {away:.0f} | {p['trip']:.0f} | {p['slower']:.2f} | {x / (len(d['gap']) / 44):.3f} |")
    lines += ["", "- Trips at crowded sites are longer because of the waits, not only because of distance: the table's sailing time without waits is well below the mean there.",
              "- Where put-off work is above zero, the pause of a dredger that never waits is the ordinary pause plus that work.", "",
              "**Limitations.** The forecasts lie outside the fleet sizes in the log. At crowded sites put-off work cannot be separated from the ordinary pause, so it stays in the pause and output with few barges may be slightly too low. "
              "The put-off work is an extrapolation, since long runs without a gap are rare where it matters. The forms of both dependences are assumptions that fit the log.", "",
              "**Speculation.** Masters who expect to wait may ease off, and crews may leave upkeep for quiet moments. The log shows the dependences, not the reasons.", ""]
    (APP / "METHODS.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
