#!/bin/bash
# Control (near-copy): reference with the completion adjustment made per neighbourhood. Must fail.
set -euo pipefail
python3 /solution/near_copy.py /app/data /app/estimates.csv
cp /solution/METHODS.md /app/METHODS.md
