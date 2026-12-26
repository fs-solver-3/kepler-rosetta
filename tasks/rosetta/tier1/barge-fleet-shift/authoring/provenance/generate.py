"""Simulator of six dredging sites and writer of the records the solver receives.

    python3 generate.py <output folder> [noise seed]

The shipped records are noise seed 31 (the default). Other seeds give independent records of the same six sites.
All quantities are synthetic. Times in minutes, one week = 10080 minutes.

The law of one site with n barges:
  loading       gamma, mean L times the ground factor of the week, coefficient of variation 0.18
  changeover    ordinary part: lognormal, mean c, coefficient of variation cvc; plus the upkeep done in it
  upkeep        every load adds about w minutes to an account; minutes in which the dredger waits for a barge
                reduce it; at each changeover the crew does the share r of what is outstanding
  round trip    (T + pace) times the sea factor of the day times gamma noise (cv 0.10), then d = 9 minutes to empty
  pace          phi times the running average (weight 1/15 per trip) of the waits this barge has met, at most 0.8 T
"""
import csv
import heapq
import math
import sys
from pathlib import Path

import numpy as np

INSTANCE, NOISE = 305, 31
WEEKS, WEEK, LEAD = 44, 10080.0, 8  # LEAD weeks run before the log starts and are not shipped
SITES = "ABCDEF"


def sites(seed=INSTANCE):
    """Hidden parameters of the six sites. Three are crowded in the log and three are short of barges."""
    g = np.random.default_rng(1000 + seed)
    crowded = g.permutation([1, 1, 1, 0, 0, 0])
    # short of barges: sheltered with hard ground (regular changeovers, much upkeep) or exposed with soft ground
    hard = iter(g.permutation([1, 0, int(g.integers(0, 2))]))
    out = []
    for i in range(6):
        full, L, T = crowded[i], g.uniform(32, 50), g.uniform(180, 330)
        h = None if full else int(next(hard))
        s = dict(L=L, cvL=0.18, c=g.uniform(6, 10) if full else g.uniform(8, 14),
                 cvc=g.uniform(0.35, 1.0) if full else g.uniform(0.22, 0.40) if h else g.uniform(0.8, 1.2),
                 T=T, cvT=0.10, d=9.0, phi=g.uniform(0.6, 0.85), cap=0.8, lam=1 / 15,
                 w=L * (g.uniform(0.04, 0.10) if full else g.uniform(0.28, 0.38) if h else g.uniform(0.01, 0.05)),
                 r=g.uniform(0.10, 0.20), crowded=int(full))
        match = (L + s["c"] + T + 9) / (L + s["c"])
        s["barges_now"] = int(np.clip(round(match * (g.uniform(1.5, 1.8) if full else g.uniform(0.68, 0.80))), 4, 14))
        out.append(s)
    return out


def fleets(S, seed=INSTANCE):
    """Three fleet sizes per site: fewer barges than now where the site is crowded, more where it is short."""
    g = np.random.default_rng(9000 + seed)
    mid = []
    for s in S:
        match = (s["L"] + s["c"] + s["T"] + 9) / (s["L"] + s["c"])
        mid.append(int(np.clip(round(match * (g.uniform(0.55, 0.85) if s["crowded"] else g.uniform(1.15, 1.4))), 3, 13)))
    return [[m - 1, m, m + 1] for m in mid]


def rough(height):
    """Wave height above 0.5 m lengthens a round trip by 10 % per metre."""
    return np.maximum(height - 0.5, 0)


def records(S, noise, instance=INSTANCE):
    g = np.random.default_rng(50000 + 100 * instance + noise)
    weeks = WEEKS + LEAD
    end = weeks * WEEK
    x = np.zeros(int(end // 1440) + 3)
    for d in range(1, len(x)):
        x[d] = 0.8 * x[d - 1] + g.normal(0, 0.6)
    height = np.round(np.exp(0.35 * x - 0.3), 1)
    logs = []
    for s in S:
        ground = np.zeros(weeks + 2)
        for k in range(1, len(ground)):
            ground[k] = 0.75 * ground[k - 1] + g.normal(0, 0.09)
        ground = np.exp(ground)
        ground /= ground[LEAD:weeks].mean()  # the average over the log is exactly one
        n = s["barges_now"]
        heap = [(g.uniform(0, 300), b) for b in range(n)]
        heapq.heapify(heap)
        waits, free, account, out = [0.0] * n, 0.0, 0.0, []
        sg = math.sqrt(math.log1p(s["cvc"] ** 2))
        while free < end:
            a, b = heapq.heappop(heap)
            account = max(0.0, account - max(a - free, 0.0))
            done = s["r"] * account
            account -= done
            ready = max(a, free)
            start = ready + done + s["c"] * math.exp(sg * g.standard_normal() - sg * sg / 2)
            wait = ready - a + done
            free = start + g.gamma(1 / s["cvL"] ** 2, s["L"] * ground[int(free // WEEK)] * s["cvL"] ** 2)
            account += s["w"] * g.gamma(9, 1 / 9)
            waits[b] += s["lam"] * (wait - waits[b])
            sea = 1 + 0.10 * max(height[min(int(free // 1440), len(height) - 1)] - 0.5, 0)
            trip = (s["T"] + min(s["phi"] * waits[b], s["cap"] * s["T"])) * sea * g.gamma(100, 0.01) + s["d"]
            out.append((b, a, start, free))
            heapq.heappush(heap, (free + trip, b))
        t = np.array(out)
        t = t[t[:, 1] >= LEAD * WEEK]
        t[:, 1:] = np.round(t[:, 1:] - LEAD * WEEK)
        logs.append(t[t[:, 3] <= WEEKS * WEEK].astype(int))
    return logs, height[LEAD * 7:(LEAD + WEEKS) * 7]


def write(out, noise=NOISE):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    S = sites()
    logs, height = records(S, noise)

    def table(name, head, rows):
        with open(out / name, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(head)
            w.writerows(rows)

    table("trip_log.csv", ["site", "barge", "alongside_min", "loading_start_min", "loading_end_min"],
          [(q, f"{q}{r[0] + 1:02d}", *r[1:]) for q, t in zip(SITES, logs) for r in t.tolist()])
    table("sea_state.csv", ["day", "wave_height_m"], [(d, f"{h:.1f}") for d, h in enumerate(height)])
    rows = [(q, s["barges_now"], n) for q, s, f in zip(SITES, S, fleets(S)) for n in f]
    table("cases.csv", ["case", "site", "barges_now", "barges"], [(f"case_{k:02d}", *r) for k, r in enumerate(rows, 1)])


if __name__ == "__main__":
    write(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else NOISE)
