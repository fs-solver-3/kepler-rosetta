"""Write season_params.csv: which departures every calibration and held-out season has.

Usage: python3 list_seasons.py
"""
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "tests"), HERE]
import seasons  # noqa: E402
import seeds  # noqa: E402

FIELDS = ["set", "seed", "stage1", "dev_share", "dev_offset", "skip_share", "skip_scale", "q", "n_circ", "n_cm", "dup_share",
          "rate_step", "assigned", "completed", "lost", "passed_over", "repeat_uploads"]
pop = seasons.load_population(os.path.join(ROOT, "tests", "population"))
with open(os.path.join(HERE, "season_params.csv"), "w", newline="\n", encoding="utf-8") as fh:
    w = csv.writer(fh, lineterminator="\n")
    w.writerow(FIELDS)
    for name, seed_list, params in (("example", [seeds.EXAMPLE_SEED], seasons.EXAMPLE), ("calibration", seeds.CALIBRATION, None),
                                    ("held_out", seeds.HELD_OUT, None)):
        for seed in seed_list:
            sample_rows, _, info = seasons.draw_season(pop, seed, params, details=True)
            p, s = info["params"], info["states"]
            w.writerow([name, seed] + [p[k] for k in FIELDS[2:12]] + [len(sample_rows), s["completed"], s["lost"], s["passed_over"], len(info["doubled"])])
print("written")
