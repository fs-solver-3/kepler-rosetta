#!/bin/bash
# Reference solution: joint log-linear conditional-likelihood capture-recapture
# with data-selected pairwise list dependence and bootstrap intervals.
# Writes /app/estimates.csv and /app/METHODS.md.
set -euo pipefail
python3 /solution/analyze.py /app/data /app/estimates.csv /app/METHODS.md
