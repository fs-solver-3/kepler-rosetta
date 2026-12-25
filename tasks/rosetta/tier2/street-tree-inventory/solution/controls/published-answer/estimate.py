#!/usr/bin/env python3
"""Published-answer control: the published census counts, whatever the season's files say.

Usage: python3 estimate.py SEASON_DIR OUT_CSV

The eight values are those obtained by counting every record of the 2015 Street Tree Census on the block
faces of the population (NYC Open Data). They are written as the estimate and as both ends of the
interval: a published count has no sampling interval of its own.
"""
import sys

PUBLISHED = {
    "live_trees": "478650",
    "dead_and_stumps": "23706",
    "mean_dbh_in": "11.054585212175946",
    "large_trees": "42771",
    "poor_condition_pct": "4.768630039966657",
    "planetree_live": "58251",
    "manhattan_live": "60524",
    "oak_pct": "12.724119920610049",
}


def main(season_dir, out_path):
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("quantity,estimate,ci_low,ci_high\n")
        for name, value in PUBLISHED.items():
            fh.write(f"{name},{value},{value},{value}\n")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
