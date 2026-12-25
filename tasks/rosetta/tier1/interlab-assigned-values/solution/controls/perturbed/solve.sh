#!/bin/bash
# Perturbed control: the reference answers with every value and interval end
# multiplied by 1.0040, which drops interval coverage just below its limit
# while the interval score and the RMS log error stay acceptable.
set -euo pipefail
python3 /solution/perturbed.py /app/data /app/assigned_values.csv
cp /solution/METHODS.md /app/METHODS.md
