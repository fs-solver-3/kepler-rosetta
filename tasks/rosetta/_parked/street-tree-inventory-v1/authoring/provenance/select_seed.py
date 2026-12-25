"""Chooses the seed of the shipped sample.

Whether one interval contains the census value depends on the luck of the one
sample that is shipped: on an unlucky sample a correct analysis with an
interval of honest width misses. To keep that luck out of the grading, seeds
are tried in order from 20151231 and the first one is kept on which both
correct analyses (solution/analyze.py and authoring/evidence/second_analysis.py)
are within one sampling SD of the census value for all eight quantities.
Nothing else about a candidate sample is looked at.

Usage: python3 select_seed.py   (prints every seed tried)
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.join(ROOT, "solution"), os.path.join(ROOT, "authoring", "evidence"), os.path.join(ROOT, "tests")]
import analyze  # noqa: E402
import design  # noqa: E402
import grading  # noqa: E402
import second_analysis  # noqa: E402

t15, t05 = design.load_census()
frame = design.build_frame(t15, t05)
trees = design.frame_trees(t15, frame)
truth = np.array([design.census_values(trees)[q] for q in analyze.QUANTITIES])
sd = np.array([float(grading.SAMPLING_SD[q]) for q in analyze.QUANTITIES])
seed = 20151231
while True:
    sample, recs = design.draw_sample(frame, trees, np.random.default_rng(seed))
    z1 = (analyze.estimate(frame, sample, recs).estimate.to_numpy() - truth) / truth / sd
    z2 = (second_analysis.estimate(frame, sample, recs).estimate.to_numpy() - truth) / truth / sd
    worst = max(np.abs(z1).max(), np.abs(z2).max())
    print(seed, "largest error in SD: reference %.2f, second %.2f" % (np.abs(z1).max(), np.abs(z2).max()), flush=True)
    if worst <= 1.0:
        print("kept", seed)
        break
    seed += 1
