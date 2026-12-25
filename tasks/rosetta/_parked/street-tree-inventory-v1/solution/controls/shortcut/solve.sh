#!/bin/bash
# Control (shortcut): simple expansion of the completed block faces. Must fail.
set -euo pipefail
python3 /solution/shortcut.py /app/data /app/estimates.csv
cp /solution/METHODS.md /app/METHODS.md
