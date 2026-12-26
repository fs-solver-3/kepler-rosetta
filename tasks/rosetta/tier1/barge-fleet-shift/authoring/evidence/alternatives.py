"""Other ways to answer the task, on the records in one folder, against the reference rates.

    python3 alternatives.py <folder with the records> <key json> [curves]

Every row is a complete set of eighteen forecasts. Trip and pause estimates come from solution/solve.py where a row shares
them with the reference, so a row differs from the reference only in what its name says.
Rows of the last two groups replace the put-off work by a simple number or curve and have the trip dependence right.
With the word "curves" only the last group is computed; curves_on_seeds.py uses that for other records.
A pause value can be used for every load or only for loads whose barge was already waiting; the better of the two is shown.
"""
import csv
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

spec = importlib.util.spec_from_file_location("reference", Path(__file__).resolve().parents[2] / "solution" / "solve.py")
ref = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ref)
folder, key = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text())
CURVES_ONLY = "curves" in sys.argv[3:]
LIMIT = json.loads((Path(__file__).resolve().parents[2] / "tests" / "limits.json").read_text())["relative_error"]


def table(name):
    with open(folder / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


cases = table("cases.csv")
truth = np.array([key[c["case"]] for c in cases])
fleets = [int(c["barges"]) for c in cases]


def run(site_parameters, copies=40, settle=700, loads=1300, seed=6):
    """The loop of the reference with two extra options: a pause that depends on the queue (q0..q4), and one that differs when the barge was waiting (busy)."""
    g = np.random.default_rng(seed)
    P = [{"q0": 0.0, "q1": 0.0, "q2": 0.0, "q3": 0.0, "q4": 0.0, "busy": 0.0, **site_parameters[c["site"]]} for c in cases]
    p = {k: np.repeat([float(s[k]) for s in P], copies) for k in P[0]}
    n = np.repeat(fleets, copies)
    R, row = len(n), np.arange(len(n))
    due = np.where(np.arange(max(fleets))[None, :] < n[:, None], g.uniform(0, 300, (R, max(fleets))), np.inf)
    waits, free, account = np.zeros_like(due), np.zeros(R), np.zeros(R)
    byqueue, sg = np.array([p[f"q{j}"] for j in range(5)]), np.sqrt(np.log1p(p["cv_pause"] ** 2))
    for k in range(settle + loads):
        if k == settle:
            t0 = free.copy()
        b = due.argmin(1)
        a = due[row, b]
        account = np.maximum(account - np.maximum(a - free, 0), 0)
        done, ready = p["share"] * account, np.maximum(a, free)
        queue = np.minimum((due <= ready[:, None]).sum(1) - 1, 4)
        pause = p["pause"] * np.exp(sg * g.standard_normal(R) - sg ** 2 / 2) + p["busy"] * (a <= free) + byqueue[queue, row]
        free = ready + done + np.maximum(pause, 0) + p["load"] * g.gamma(1 / p["cv_load"] ** 2) * p["cv_load"] ** 2
        account += p["work"] - done
        waits[row, b] += p["memory"] * (ready - a + done - waits[row, b])
        due[row, b] = free + (p["trip"] + np.minimum(p["slower"] * waits[row, b], 0.8 * p["trip"])) * g.gamma(1 / p["cv_trip"] ** 2) * p["cv_trip"] ** 2 + ref.EMPTYING
    return loads / (free - t0).reshape(len(cases), copies).mean(1) * ref.WEEK


log = table("trip_log.csv")
rough = np.array([max(float(r["wave_height_m"]) - 0.5, 0) for r in table("sea_state.csv")])
names = sorted({r["site"] for r in log})
D = {s: ref.measure([r for r in log if r["site"] == s], rough) for s in names}
trips, memory = ref.pace([D[s] for s in names])
full = {s: np.mean(D[s]["gap"] == 0) > 0.9 for s in names}
usual, both, own, state = {}, {}, {}, {}
for s, (base, slower, k) in zip(names, trips):
    d, w = D[s], D[s]["wait"]
    ok = np.isfinite(d["away"])
    one = np.ones(ok.sum())
    b0, k0, res = ref.trip_fit(d["away"][ok], d["rough"][ok], one[:, None])
    b1, k1, _ = ref.trip_fit(d["away"][ok], d["rough"][ok], np.c_[one, w[ok]])
    free_trip = lambda b, q: b * (1 + q * rough.mean()) - ref.EMPTYING
    common = dict(load=d["load"].mean(), cv_load=d["load"].std() / d["load"].mean(), cv_pause=float(np.clip(d["pause"].std() / d["pause"].mean(), .2, 1.5)), memory=memory)
    flat = dict(common, trip=free_trip(b0[0], k0), slower=0.0, cv_trip=res.std(), pause=d["pause"].mean(), work=0.0, share=0.1)
    usual[s] = flat
    c, work, share, _ = (d["pause"].mean(), 0.0, 0.1, 0.0) if full[s] else ref.upkeep(d)
    both[s] = dict(common, trip=free_trip(base, k), slower=slower, cv_trip=0.10, pause=c, work=work, share=share)
    waiting = d["gap"] == 0
    waited = d["pause"][waiting].mean() if waiting.sum() > 20 else d["pause"].mean()
    own[s] = dict(flat, trip=free_trip(b1[0], k1), pause=waited)
    state[s] = dict(flat, trip=free_trip(b1[0], k1), slower=max(b1[1], 0.0), memory=1.0)
for s in names:  # pause by queue length, for the state-dependent row
    r = sorted((x for x in log if x["site"] == s), key=lambda x: int(x["loading_end_min"]))
    a, e = np.array([int(x["alongside_min"]) for x in r]), np.array([int(x["loading_end_min"]) for x in r])
    ready = np.r_[a[0], np.maximum(a[1:], e[:-1])]
    queue = np.minimum(np.searchsorted(a, ready, side="right") - np.arange(len(a)) - 1, 4)
    level, last = [], D[s]["pause"].mean()
    for j in range(5):
        if (queue == j).sum() > 15:
            last = D[s]["pause"][queue == j].mean()
        level.append(last)
    state[s].update(pause=level[0], **{f"q{j}": level[j] - level[0] for j in range(1, 5)})
wait_pause = {s: (D[s]["pause"][D[s]["gap"] == 0].mean() if (D[s]["gap"] == 0).sum() > 20 else D[s]["pause"].mean()) for s in names}
only = lambda base, **kw: {s: dict(base[s], **{k: v[s] for k, v in kw.items()}) for s in names}
quick = {s: usual[s]["trip"] * (1 - 1.28 * usual[s]["cv_trip"]) for s in names}
mean = {s: D[s]["pause"].mean() for s in names}
lent = np.mean([mean[s] for s in names if full[s]])
lend = {s: mean[s] if full[s] else lent for s in names}
crowded = np.array([full[c["site"]] for c in cases])

group = {}
if not CURVES_ONLY:
    group["usual model"] = {
        "usual model: mean trip, mean pause": run(usual),
        "pause of loads whose barge was waiting": run(only(usual, pause=wait_pause)),
        "trip against the wait before the same load": run(own),
        "trip by last wait, pause by queue length": run(state)}
    group["one dependence missed"] = {
        "trip dependence only": run({s: dict(both[s], pause=mean[s], work=0.0) for s in names}),
        "put-off work only": run({s: dict(usual[s], pause=both[s]["pause"], work=both[s]["work"], share=both[s]["share"]) for s in names})}
    quick_run = run(only(usual, trip=quick))
    u = group["usual model"]["usual model: mean trip, mean pause"]
    group["hand rules"] = {
        "fastest tenth of trips": quick_run,
        "pause of the crowded sites everywhere": run(only(usual, pause=lend)),
        "both of these": run({s: dict(usual[s], trip=quick[s] if full[s] else usual[s]["trip"], pause=lend[s]) for s in names}),
        "fastest tenth of trips, output x 0.83": quick_run * .83,
        "usual model, output x 0.83": u * .83,
        "fastest tenth where crowded, else usual x 0.83": np.where(crowded, quick_run, u * .83),
        "fastest tenth where crowded, else usual x 0.90": np.where(crowded, quick_run, u * .90),
        "today's loads per barge times barges": np.array([len(D[c["site"]]["gap"]) / 44 / D[c["site"]]["n"] * int(c["barges"]) for c in cases])}


def one_number(value):
    """value: pause per site short of barges. Trip dependence as in the reference."""
    every, waiting = {}, {}
    for s in names:
        plain = dict(both[s], work=0.0)
        after_gap = D[s]["pause"][D[s]["gap"] > 0]
        after_gap = after_gap.mean() if len(after_gap) > 20 else mean[s]
        v = float(np.clip(value[s], 1, 80)) if s in value else None
        every[s] = plain if v is None else dict(plain, pause=v)
        waiting[s] = plain if v is None else dict(plain, pause=after_gap, busy=v - after_gap)
    return min((run(every), run(waiting)), key=lambda x: np.abs(x / truth - 1).max())


def smooth(x, q):
    out, level = np.empty(len(x)), x[:50].mean()
    for i, v in enumerate(x):
        level += q * (v - level)
        out[i] = level
    return out


short, stand_in, simple, curves = [s for s in names if not full[s]], {}, {}, {}
quantiles = (.75, .80, .85, .90, .95, .975, .99)
for s in short:
    d = D[s]
    gap, y, n = d["gap"].copy(), d["pause"], len(d["gap"])
    gap[0] = 1
    lag = np.array([np.r_[np.full(j, np.nan), gap[:n - j]] for j in range(16)])

    def at_no_gap(X):
        X = np.c_[np.ones(n), X]
        use = ~np.isnan(X).any(1)
        return np.linalg.lstsq(X[use], y[use], rcond=None)[0][0]

    put = lambda table, name, v: table.setdefault(name, {}).__setitem__(s, float(v))
    put(stand_in, "mean pause of the crowded sites", lent)
    put(stand_in, "largest mean pause of the crowded sites", max(mean[q] for q in names if full[q]))
    put(stand_in, "own pause x ratio of the two groups", mean[s] * lent / np.mean([mean[q] for q in short]))
    for q in quantiles:
        put(stand_in, f"{q:.1%} quantile of the pauses", np.quantile(y, q))
    for m in (1, 3, 8, 16):
        put(stand_in, f"regression on the last {m} gaps, at none", at_no_gap(lag[:m].T))
    for m in (3, 8, 16):
        put(stand_in, f"regression on the sum of {m} gaps, at none", at_no_gap(lag[:m].sum(0)[:, None]))
    i = np.arange(n)
    since = i - np.maximum.accumulate(np.where(gap == 0, -1, i))
    for m in (2, 3, 5, 8):
        r = m
        while (since >= r).sum() < 20 and r > 1:
            r -= 1
        put(simple, f"mean pause after {m} loads without a gap", y[since >= r].mean())
    eight = lag[:8].sum(0)
    use = ~np.isnan(eight)
    put(simple, "mean pause of the 5 % with least gap time", y[use][eight[use] <= np.quantile(eight[use], .05)].mean())
    # curves with a fitted memory
    late, y1 = slice(60, None), y[60:]

    def line(x):
        A = np.c_[np.ones(len(y1)), x[late]]
        b = np.linalg.lstsq(A, y1, rcond=None)[0]
        return ((y1 - A @ b) ** 2).sum(), b

    rates_ = 1 / np.array([1, 1.5, 2, 3, 4, 6, 8, 11, 15, 20, 30, 45.])
    q = min(rates_, key=lambda q: line(smooth(gap, q))[0])
    x = smooth(gap, q)[late]
    put(curves, "line in smoothed gap time", line(smooth(gap, q))[1][0])
    fit = min((least_squares(lambda p: p[0] + p[1] * np.exp(-x / np.exp(p[2])) - y1, [y1.mean(), 1, t]) for t in (1, 2.5, 4)), key=lambda f: f.cost).x
    put(curves, "curve in smoothed gap time", fit[0] + fit[1])
    part = lambda q: smooth(gap, q) / (smooth(gap, q) + smooth(d["load"] + y, q))
    put(curves, "line in smoothed share of gap time", min((line(part(q)) for q in rates_), key=lambda f: f[0])[1][0])
    fit = min((least_squares(lambda p: p[0] + p[1] * (1 - np.exp(-since[late] / np.exp(p[2]))) - y1, [y1.mean(), 1, t], bounds=([-50, -100, -2], [100, 100, 4]))
               for t in (0, 1, 2)), key=lambda f: f.cost).x
    put(curves, "saturating curve in loads since the last gap", fit[0] + fit[1])
if not CURVES_ONLY:
    group["one number for the pause, trip dependence right"] = {k: one_number(v) for k, v in stand_in.items()}
    group["pause after unbroken work, trip dependence right"] = {k: one_number(v) for k, v in simple.items()}
group["pause curve with a fitted memory, trip dependence right (added after the other results were known)"] = {k: one_number(v) for k, v in curves.items()}

print("reference parameters in this script:", f"worst error {np.abs(run(both) / truth - 1).max():.3f}")
for g, part in group.items():
    print(f"\n{g}")
    for name, x in part.items():
        e = np.abs(x / truth - 1)
        inside = sorted({c["site"] for c, v in zip(cases, e) if v > LIMIT})
        print(f"  {name:48s} {'within the limit' if e.max() <= LIMIT else 'fails'}  worst {e.max():.3f}  outside {(e > LIMIT).sum():2d} of 18  at sites {''.join(inside) or '-'}")
if not CURVES_ONLY:
    wrong = [np.abs(x / truth - 1).max() for g in list(group)[:4] for x in group[g].values()]
    print(f"\nfirst four groups: {len(wrong)} rows, smallest worst error {min(wrong):.3f}; {sum(w <= LIMIT for w in wrong)} within the limit")
