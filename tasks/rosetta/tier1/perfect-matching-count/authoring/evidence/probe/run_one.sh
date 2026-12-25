#!/bin/bash
# One isolated local mirror attempt at perfect-matching-count.
#   PROBE_ROOT=<scratch dir outside the task tree> run_one.sh <label> [effort=low] [model=claude-opus-5-6] [cap_sec=10800]
# The attempt sees only the wrapper note below, instruction.md and the input
# matrix. The full event stream (every tool call) is kept in transcript.jsonl so
# the method, the compute time and any out-of-workspace access can be audited.
#
# Two answer states are kept, because they can differ:
#   answer_at_turn_end.json  what existed when the agent ended its turn (what a
#                            grader that runs straight after the agent would see)
#   app/answer.json          what exists after any program the attempt left
#                            running has been allowed to finish inside the cap
# Run this from a directory that is NOT inside the attempt workspace.
set -u
LABEL="$1"; EFFORT="${2:-low}"; MODEL="${3:-claude-opus-5-6}"; CAP="${4:-10800}"
TASK="$(cd "$(dirname "$0")/../../.." && pwd)"
ROOT="${PROBE_ROOT:?set PROBE_ROOT to a scratch directory outside the task tree}"
OUT="$ROOT/$LABEL"
if [ -e "$OUT" ]; then echo "refusing to reuse $OUT" >&2; exit 2; fi
mkdir -p "$OUT/app/data"
cp "$TASK/environment/data/matrix.csv" "$OUT/app/data/matrix.csv"
{
  echo "Your workspace is the current directory; where the task says /app use ./app (so /app/data/matrix.csv is ./app/data/matrix.csv and results go to ./app/answer.json and ./app/METHODS.md). Use only files inside the current directory: do not read, list or search anything outside it, and do not use the internet. This machine has 4 CPU cores; python3 (with numpy) and gcc are available; do not install packages. Nobody will answer questions. Do not end your turn while a computation you started is still running: wait for it, then finish by writing the required files."
  echo
  cat "$TASK/instruction.md"
} > "$OUT/brief.md"

# Processes the attempt left behind: working directory or executable inside its workspace.
leftovers() {
  local p cwd exe
  for p in $(pgrep -u "$(id -u)"); do
    cwd=$(readlink "/proc/$p/cwd" 2>/dev/null) || continue
    exe=$(readlink "/proc/$p/exe" 2>/dev/null)
    case "$cwd" in "$OUT"|"$OUT"/*) echo "$p"; continue ;; esac
    case "$exe" in "$OUT"/*) echo "$p" ;; esac
  done
}
# Total CPU seconds used so far by the given pids.
cpu_seconds() {
  local total=0 t p
  for p in "$@"; do
    t=$(ps -o cputimes= -p "$p" 2>/dev/null | tr -d ' ')
    total=$(( total + ${t:-0} ))
  done
  echo "$total"
}

start=$(date +%s)
( cd "$OUT" && timeout -k 30 "$CAP" claude -p --model "$MODEL" --effort "$EFFORT" \
    --allowedTools "Bash,Read,Write,Edit,Glob,Grep" \
    --output-format stream-json --verbose < brief.md > transcript.jsonl 2> err.txt )
code=$?
turn_secs=$(( $(date +%s) - start ))
if [ -f "$OUT/app/answer.json" ]; then cp -p "$OUT/app/answer.json" "$OUT/answer_at_turn_end.json"; fi

left="$(leftovers | tr '\n' ' ')"
note="none"
if [ -n "${left// /}" ]; then
  # shellcheck disable=SC2086
  ps -o pid,etime,cputimes,cmd -p "$(echo $left | tr ' ' ',')" > "$OUT/leftover_processes.txt" 2>&1
  # Let a still-working program finish inside the same overall cap, so no compute
  # evidence is thrown away; stop waiting once the leftovers sit idle for a minute.
  note="waited"
  # shellcheck disable=SC2046
  last=$(cpu_seconds $(leftovers)); idle=0
  while [ -n "$(leftovers)" ] && [ $(( $(date +%s) - start )) -lt "$CAP" ]; do
    sleep 20
    # shellcheck disable=SC2046
    now=$(cpu_seconds $(leftovers))
    if [ "$now" -gt "$last" ]; then idle=0; else idle=$(( idle + 1 )); fi
    last=$now
    if [ "$idle" -ge 3 ]; then note="idle-killed"; break; fi
  done
  if [ -n "$(leftovers)" ] && [ "$note" = "waited" ]; then note="cap-killed"; fi
  for p in $(leftovers); do kill "$p" 2>/dev/null; done
  sleep 2
  for p in $(leftovers); do kill -KILL "$p" 2>/dev/null; done
fi
echo "$LABEL exit=$code turn_secs=$turn_secs total_secs=$(( $(date +%s) - start )) leftovers=$note end=$(date -u +%H:%M:%S)" >> "$ROOT/done.txt"
