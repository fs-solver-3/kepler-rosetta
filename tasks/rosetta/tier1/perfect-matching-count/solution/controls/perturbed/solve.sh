#!/bin/bash
# Perturbed: the exact count moved just outside the grader's limit. The grader
# requires exact integer equality, so the smallest possible perturbation (the
# true count plus one) is the closest wrong answer and must be rejected.
set -eu
mkdir -p /app
python3 -I /solution/write_answer.py /solution/value.txt /app/answer.json
cat > /app/METHODS.md <<'EOF'
# Methods
Reports the exact permanent plus one, the closest integer to the true count.
Used to confirm the grader enforces exact equality with no tolerance.
EOF
