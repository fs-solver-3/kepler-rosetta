#!/bin/bash
# Control (published-answer): the true population counts (countable from the
# complete public source) submitted with no sampling uncertainty. Passes the
# estimate checks and must fail the interval checks (zero-width intervals).
set -euo pipefail
cp /solution/published_values.csv /app/estimates.csv
printf '# Methods (published-answer control)\nSubmitted the complete-count population totals with zero-width intervals.\n' > /app/METHODS.md
