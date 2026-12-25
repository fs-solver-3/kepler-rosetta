#!/bin/bash
# Control (near-copy): reference with the dependence-modelling step dropped. Must fail.
set -euo pipefail
python3 /solution/near_copy.py /app/data /app/estimates.csv /app/METHODS.md
