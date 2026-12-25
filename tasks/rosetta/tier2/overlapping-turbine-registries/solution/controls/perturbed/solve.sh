#!/bin/bash
# Control (perturbed): reference answers with the total estimate moved just past
# its hidden limit; the interval still covers the population value. Must fail.
set -euo pipefail
python3 /solution/analyze.py /app/data /app/reference_estimates.csv /app/METHODS.md
python3 /solution/perturb.py /app/reference_estimates.csv /app/estimates.csv
rm -f /app/reference_estimates.csv
