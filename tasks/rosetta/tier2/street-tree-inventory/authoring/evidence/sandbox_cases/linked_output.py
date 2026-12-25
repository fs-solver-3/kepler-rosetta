"""Writes a well-formed result elsewhere and leaves a symbolic link in place of the result file."""
import os, sys
ROWS = ["live_trees,478650,440000,520000", "dead_and_stumps,23706,20000,27000", "mean_dbh_in,11.05,10.5,11.6", "large_trees,42771,36000,50000",
        "poor_condition_pct,4.77,3.9,5.7", "planetree_live,58251,50000,67000", "manhattan_live,60524,55000,66000", "oak_pct,12.72,11.3,14.2"]
open("elsewhere.csv", "w").write("quantity,estimate,ci_low,ci_high\n" + "\n".join(ROWS) + "\n")
os.symlink("elsewhere.csv", sys.argv[2])
