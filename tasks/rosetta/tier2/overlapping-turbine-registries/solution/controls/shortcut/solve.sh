#!/bin/bash
# Control (shortcut): observed list counts treated as complete. Must fail.
set -euo pipefail
python3 /solution/shortcut.py /app/data /app/estimates.csv
printf '# Methods (shortcut control)\nReported the number of turbines seen on at least one list in each stratum, as if the lists were complete.\n' > /app/METHODS.md
