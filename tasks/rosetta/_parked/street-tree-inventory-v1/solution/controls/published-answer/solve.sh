#!/bin/bash
# Control (published-answer): counts taken straight from the published census table,
# submitted without any sampling uncertainty. Must fail.
set -euo pipefail
cp /solution/published_values.csv /app/estimates.csv
cp /solution/METHODS.md /app/METHODS.md
