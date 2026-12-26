"""Control "shortcut": the match-factor sum on the back of an envelope.

Mean loading time, mean pause and mean sailing time per site come straight from the log. With n barges the site then
completes n loads per free cycle, or as many as the dredger can load, whichever is less. No waiting is simulated, and both
the sailing time and the pause are taken to be the same with every number of barges.
"""
import csv
import json
import os
from collections import defaultdict
from pathlib import Path

APP = Path(os.environ.get("TASK_APP", "/app"))
WEEK = 10080


def table(name):
    with open(APP / "data" / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


log = defaultdict(list)
for r in table("trip_log.csv"):
    log[r["site"]].append((int(r["loading_end_min"]), int(r["loading_start_min"]), int(r["alongside_min"]), r["barge"]))
mean = {}
for site, loads in log.items():
    loads.sort()
    left, last, sail, pause, load = {}, None, [], [], []
    for end, start, back, barge in loads:
        if barge in left:
            sail.append(back - left[barge])
        if last is not None:
            pause.append(start - max(back, last))
        load.append(end - start)
        left[barge] = last = end
    mean[site] = [sum(x) / len(x) for x in (sail, pause, load)]
answer = {}
for c in table("cases.csv"):
    sail, pause, load = mean[c["site"]]
    answer[c["case"]] = round(min(int(c["barges"]) * WEEK / (sail + pause + load), WEEK / (pause + load)), 2)
(APP / "forecast.json").write_text(json.dumps(answer, indent=1) + "\n", encoding="utf-8")
(APP / "METHODS.md").write_text("# Methods\n\nMean loading, pause and sailing times per site from the trip log. Output is the smaller of the output of the "
                                "barges and the output of the dredger. No waiting was simulated.\n", encoding="utf-8")
