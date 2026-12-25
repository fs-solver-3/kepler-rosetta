"""Replays the sample design on the full census to measure analysis errors.

For each replicate a new sample is drawn with authoring/provenance/design.py
(including the departures from the written protocol) and analysed by the
reference, the second analysis and seven incomplete analyses. Results go to
replicates.npz; summarise.py turns them into the tables quoted in README.md.

Usage: python3 replicate_design.py <n> <first_seed> [out.npz]
"""
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "authoring", "provenance"), os.path.join(ROOT, "solution"), HERE]
import analyze  # noqa: E402
import design  # noqa: E402
import incomplete  # noqa: E402
import second_analysis  # noqa: E402

METHODS = ["reference", "second", "nominal_design", "within_nta", "protocol_stage1", "keep_duplicates", "no_unit_fix", "unweighted_rating", "expansion"]


def run(n_rep, first_seed, out):
    t15, t05 = design.load_census()
    frame = design.build_frame(t15, t05)
    trees = design.frame_trees(t15, frame)
    truth = np.array([design.census_values(trees)[q] for q in analyze.QUANTITIES])
    res = np.full((len(METHODS), n_rep, len(truth), 3), np.nan)
    t0 = time.time()
    for r in range(n_rep):
        sample, recs = design.draw_sample(frame, trees, np.random.default_rng(first_seed + r))
        tables = [
            analyze.estimate(frame, sample, recs),
            second_analysis.estimate(frame, sample, recs),
            incomplete.nominal_design(frame, sample, recs),
            incomplete.within_nta(frame, sample, recs),
            incomplete.protocol_stage1(frame, sample, recs),
            incomplete.keep_duplicates(frame, sample, recs),
            incomplete.no_unit_fix(frame, sample, recs),
            incomplete.unweighted_rating(frame, sample, recs),
            incomplete.expansion(frame, sample, recs),
        ]
        for m, tab in enumerate(tables):
            res[m, r] = tab[["estimate", "ci_low", "ci_high"]].to_numpy()
        if r % 10 == 9:
            print(r + 1, round(time.time() - t0), flush=True)
            np.savez(out, res=res[:, : r + 1], truth=truth, methods=METHODS, quantities=analyze.QUANTITIES, first_seed=first_seed)
    np.savez(out, res=res, truth=truth, methods=METHODS, quantities=analyze.QUANTITIES, first_seed=first_seed)


if __name__ == "__main__":
    run(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else os.path.join(HERE, "replicates.npz"))
