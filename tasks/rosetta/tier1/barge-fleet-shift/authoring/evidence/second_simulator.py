"""Check of the reference rates with a second simulator: one site, one event at a time, one long run per case.

    python3 second_simulator.py <folder with the records> <key json> [loads per case]

It shares no simulation code with truth.py (scalar event queue and Python's own random numbers against arrays of copies).
Only the parameter table and the case list come from generate.py.
"""
import csv
import heapq
import json
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "provenance"))
from generate import sites


def long_run(s, n, rough, loads, seed, settle=20000):
    rnd = random.Random(seed)
    gamma, gauss, push, pop = rnd.gammavariate, rnd.gauss, heapq.heappush, heapq.heappop
    sg = math.sqrt(math.log1p(s["cvc"] ** 2))
    kL, aL, kT, aT = s["cvL"] ** -2, s["L"] * s["cvL"] ** 2, s["cvT"] ** -2, s["cvT"] ** 2
    sea, most, free, account = 1 + 0.10 * rough, s["cap"] * s["T"], 0.0, 0.0
    queue = [(60.0 * b, b) for b in range(n)]
    average = [0.0] * n
    marks = []  # time at the end of each of 100 equal stretches, for the standard error
    for k in range(settle + loads):
        if k >= settle and (k - settle) % (loads // 100) == 0:
            marks.append(free)
        back, b = pop(queue)
        if back > free:
            account = max(account - (back - free), 0.0)
            begin = back
        else:
            begin = free
        upkeep = s["r"] * account
        account += s["w"] * gamma(9, 1 / 9) - upkeep
        average[b] += s["lam"] * (begin - back + upkeep - average[b])
        free = begin + upkeep + s["c"] * math.exp(gauss(0, sg) - sg * sg / 2) + gamma(kL, aL)
        push(queue, (free + (s["T"] + min(s["phi"] * average[b], most)) * sea * gamma(kT, aT) + s["d"], b))
    marks.append(free)
    part = [y - x for x, y in zip(marks, marks[1:])]
    mean = sum(part) / 100
    sd = math.sqrt(sum((q - mean) ** 2 for q in part) / 99)
    return loads / (free - marks[0]) * 10080, sd / mean / 10


if __name__ == "__main__":
    folder, key = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text())
    loads = int(sys.argv[3]) if len(sys.argv) > 3 else 600000
    with open(folder / "sea_state.csv") as f:
        h = [float(r["wave_height_m"]) for r in csv.DictReader(f)]
    rough, S, worst = sum(max(x - 0.5, 0) for x in h) / len(h), dict(zip("ABCDEF", sites())), 0
    with open(folder / "cases.csv") as f:
        for i, c in enumerate(csv.DictReader(f)):
            x, e = long_run(S[c["site"]], int(c["barges"]), rough, loads, 4000 + i)
            worst = max(worst, abs(x / key[c["case"]] - 1))
            print(f"{c['case']} {c['site']}{c['barges']:>3}  second simulator {x:8.3f} (standard error {e:.3%})  key {key[c['case']]:8.3f}  difference {x / key[c['case']] - 1:+.3%}", flush=True)
    print(f"largest difference {worst:.3%}")
