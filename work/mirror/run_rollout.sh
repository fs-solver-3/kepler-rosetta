#!/bin/bash
# run.sh <label> <task_dir> <effort> <model>
d="$(pwd)/$1"; T=$2
mkdir -p "$d/app" && cp -r "$T/environment/data" "$d/app/"
{ echo "You are solving a data-analysis task. Your workspace is the current directory; where the task says /app use ./app (so /app/data is ./app/data and results go to ./app/estimates.csv and ./app/METHODS.md). Use only files inside the current directory: do not read, list or search anything outside it, and do not use the internet. Python 3 with numpy, scipy and pandas is available as python3; do not install packages. Nobody will answer questions. Finish by writing the required files."; echo; cat "$T/instruction.md"; } > "$d/brief.md"
start=$(date +%s)
cd "$d" && timeout -k 10 5400 claude -p --model "${4:-claude-opus-5-6}" --effort "${3:-low}" --allowedTools "Bash,Read,Write,Edit,Glob,Grep" < brief.md > answer.md 2> err.txt
echo "$1 exit $? $(( $(date +%s) - start ))s" >> ../done.txt
