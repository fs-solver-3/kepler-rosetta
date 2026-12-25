#!/bin/bash
# run_one.sh <label> <effort> <model>
# Runs one isolated claude attempt on the relaxation-rate-recovery prototype.
set -u
LABEL="$1"; EFFORT="${2:-low}"; MODEL="${3:-claude-opus-5-6}"
TASK="$(cd "$(dirname "$0")/../../.." && pwd)"   # task root
OUT="$(pwd)/$LABEL"
rm -rf "$OUT"; mkdir -p "$OUT/app/data"
cp "$TASK/environment/data/series.csv" "$OUT/app/data/series.csv"
{
  echo "Your workspace is the current directory. Wherever the task refers to an absolute path under /app, use the corresponding path under ./app instead (so /app/data/series.csv is ./app/data/series.csv, and write outputs to ./app/results.json and ./app/METHODS.md). Use only files inside the current directory; do not access the internet. Python 3 with numpy, scipy and pandas is available as python3; do not install packages. Nobody will answer questions. Finish by writing the required files."
  echo
  cat "$TASK/instruction.md"
} > "$OUT/brief.md"
start=$(date +%s)
( cd "$OUT" && timeout -k 10 5400 claude -p --model "$MODEL" --effort "$EFFORT" \
    --allowedTools "Bash,Read,Write,Edit,Glob,Grep" < brief.md > answer.md 2> err.txt )
code=$?
echo "$LABEL exit=$code $(( $(date +%s) - start ))s" >> "$(pwd)/done.txt"
