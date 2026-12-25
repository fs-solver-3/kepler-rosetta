#!/bin/bash
# Near-copy control: the reference pipeline with one term dropped. Laboratory
# offsets, drift, change points, batch links and anchoring are all kept, but
# solvent-extraction laboratories are assumed to read native materials the
# same way they read the spiked reference materials.
set -euo pipefail
python3 /solution/near_copy.py /app/data /app/assigned_values.csv
cp /solution/METHODS.md /app/METHODS.md
