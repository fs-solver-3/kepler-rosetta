#!/bin/bash
# Near-copy: the reference pipeline with one step dropped -- the exact integer is
# reconstructed from only two CRT moduli instead of three, so the value wraps
# modulo p1*p2 and no longer matches the true permanent (which exceeds p1*p2).
set -eu
mkdir -p /app
python3 -I /solution/write_answer.py /solution/value.txt /app/answer.json
cat > /app/METHODS.md <<'EOF'
# Methods
Computed the permanent via Ryser + CRT, but reconstructed from two 61-bit primes
instead of three. The product of two moduli is smaller than the true count, so
the reconstructed integer is the permanent reduced modulo p1*p2.
EOF
