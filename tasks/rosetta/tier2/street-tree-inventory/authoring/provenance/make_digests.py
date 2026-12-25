"""Record the digest of every held-out season in tests/season_digests.csv.

Usage: python3 make_digests.py

The verifier draws each held-out season again from the sealed population and stops
without a reward if a season does not reproduce the digest recorded here.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "tests"), HERE]
import seasons  # noqa: E402
import seeds  # noqa: E402

pop = seasons.load_population(os.path.join(ROOT, "tests", "population"))
with open(os.path.join(ROOT, "tests", "season_digests.csv"), "w", newline="\n", encoding="utf-8") as fh:
    fh.write("seed,sha256\n")
    for seed in seeds.HELD_OUT:
        fh.write(f"{seed},{seasons.digest(*seasons.season_files(*seasons.draw_season(pop, seed)))}\n")
print(len(seeds.HELD_OUT), "digests written")
