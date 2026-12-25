#!/usr/bin/env python3
"""Near-copy control: the reference pipeline with the list-dependence step omitted
(covariate-only conditional-independence model, pairs=[]). Must fail: the lists are
positively associated, so this biases the totals downward."""
import sys
sys.path.insert(0, "/solution")
import analyze

if __name__ == "__main__":
    analyze.run(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None, pairs=[])
