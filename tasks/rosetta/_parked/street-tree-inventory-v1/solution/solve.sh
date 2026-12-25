#!/bin/bash
# Reference solution: design-based estimates with a raked completion adjustment
# and jackknife intervals. Writes /app/estimates.csv and /app/METHODS.md.
set -euo pipefail
python3 /solution/analyze.py /app/data /app/estimates.csv
cp /solution/METHODS.md /app/METHODS.md
