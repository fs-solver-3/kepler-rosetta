#!/bin/bash
# Control (perturbed): reference answers with one estimate moved just past its hidden limit. Must fail.
set -euo pipefail
python3 /solution/analyze.py /app/data /app/reference_estimates.csv
python3 /solution/perturb.py /app/reference_estimates.csv /app/estimates.csv
rm /app/reference_estimates.csv
cp /solution/METHODS.md /app/METHODS.md
