#!/bin/bash
# Shortcut control: treat every measurand on its own and report the consensus
# of the laboratories (median, with a MAD-based interval). No calibration model.
set -euo pipefail
python3 /solution/shortcut.py /app/data/results.csv /app/data/reference_values.csv /app/assigned_values.csv
cp /solution/METHODS.md /app/METHODS.md
