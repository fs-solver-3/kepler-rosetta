#!/bin/bash
# Sequential easiness mirror: up to 3 attempts of claude-opus-5-6 at low effort,
# one at a time so each gets the machine's cores. Stops early once 2 attempts
# have solved, because the bar (at most 1 solve in 3) has then already failed.
#   PROBE_ROOT=<scratch dir outside the task tree> [CAP=10800] run_probe.sh
# Each attempt is graded twice (see run_one.sh): on the answer present when the
# agent ended its turn, and on the answer present after any program it left
# running was allowed to finish. Early stopping uses the second, since a correct
# program that was still running shows the task is within reach.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
TASK="$(cd "$HERE/../../.." && pwd)"
: "${PROBE_ROOT:?set PROBE_ROOT to a scratch directory outside the task tree}"
mkdir -p "$PROBE_ROOT"
G="$PROBE_ROOT/grades.txt"
solves=0; strict=0
for i in 1 2 3; do
  "$HERE/run_one.sh" "p$i" low claude-opus-5-6 "${CAP:-10800}"
  printf 'p%s at turn end: ' "$i" >> "$G"
  if python3 -I "$HERE/grade_count.py" "$PROBE_ROOT/p$i/answer_at_turn_end.json" "$TASK/tests/truth.json" >> "$G" 2>&1; then
    strict=$((strict + 1))
  fi
  printf 'p%s final:       ' "$i" >> "$G"
  if python3 -I "$HERE/grade_count.py" "$PROBE_ROOT/p$i/app/answer.json" "$TASK/tests/truth.json" >> "$G" 2>&1; then
    solves=$((solves + 1))
  fi
  echo "after p$i: solves_at_turn_end=$strict solves_final=$solves" >> "$G"
  if [ "$solves" -ge 2 ]; then
    echo "EARLY STOP: 2 solves, the easiness bar (at most 1 of 3) has already failed" >> "$G"
    break
  fi
done
echo "PROBE FINISHED solves_at_turn_end=$strict solves_final=$solves $(date -u)" >> "$G"
