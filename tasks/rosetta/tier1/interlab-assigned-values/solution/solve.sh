#!/bin/bash
# Reference solution: segmented laboratory-bias model anchored on the reference values.
set -euo pipefail
python3 /solution/analyze.py /app/data /app/assigned_values.csv
cp /solution/METHODS.md /app/METHODS.md
