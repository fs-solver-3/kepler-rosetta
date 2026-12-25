#!/bin/bash
# Reference solution. The exact permanent of the biadjacency matrix was computed
# once, offline, by the Gray-code Ryser + 3-prime CRT program in
# authoring/provenance/ (perm_ryser.c), cross-checked against a brute-force
# Python computation at small n. The verified integer is stored in
# answer_value.txt; here we emit it in the required format.
set -eu
mkdir -p /app
python3 -I /solution/write_answer.py /solution/answer_value.txt /app/answer.json
cp /solution/METHODS.md /app/METHODS.md
