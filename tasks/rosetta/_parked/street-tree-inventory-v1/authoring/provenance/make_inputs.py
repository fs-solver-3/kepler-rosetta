"""Writes the task inputs and the sealed census values.

Usage: python make_inputs.py <seed>

Reads the census pages in raw/ (see SOURCES.md), builds the frame, draws the
sample with design.py and writes
  environment/data/frame_blocks.csv, sample_blocks.csv, trees.csv
  tests/census_values.csv
  authoring/provenance/defects.json (which neighbourhoods carry each departure)
"""
import json
import os
import sys

import numpy as np

import design

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
ORDER = ["live_trees", "dead_and_stumps", "mean_dbh_in", "large_trees",
         "poor_condition_pct", "planetree_live", "manhattan_live", "oak_pct"]


def main(seed):
    t15, t05 = design.load_census()
    frame = design.build_frame(t15, t05)
    trees = design.frame_trees(t15, frame)
    sample, records, defects = design.draw_sample(frame, trees, np.random.default_rng(seed), details=True)
    data = os.path.join(ROOT, "environment", "data")
    kw = dict(index=False, lineterminator="\n")
    frame.to_csv(os.path.join(data, "frame_blocks.csv"), **kw)
    sample.to_csv(os.path.join(data, "sample_blocks.csv"), **kw)
    records.to_csv(os.path.join(data, "trees.csv"), **kw)
    values = design.census_values(trees)
    with open(os.path.join(ROOT, "tests", "census_values.csv"), "w", newline="\n", encoding="utf-8") as fh:
        fh.write("quantity,census_value\n")
        for q in ORDER:
            fh.write(f"{q},{values[q]!r}\n")
    with open(os.path.join(HERE, "defects.json"), "w", encoding="utf-8") as fh:
        json.dump({"seed": seed, "deviating_block_selection": [str(n) for n in defects["deviating"]],
                   "circumference_entries": [str(n) for n in defects["girth"]],
                   "stage1_size_measure_used": "number of block faces",
                   "block_faces_uploaded_twice": defects["doubled"]}, fh, indent=1)
        fh.write("\n")
    print(len(frame), len(sample), (sample.disposition == "completed").sum(), len(records))


if __name__ == "__main__":
    main(int(sys.argv[1]))
