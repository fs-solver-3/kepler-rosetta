#!/bin/bash
# Resumable ground-truth: compute the permanent mod each prime, append to residues.txt.
set -u
cd "$(dirname "$0")"
MAT=../../environment/data/matrix.csv
export OMP_NUM_THREADS=4
touch residues.txt
for p in $(cat primes.txt); do
  if grep -q "^$p " residues.txt; then echo "prime $p already done, skipping"; continue; fi
  echo "=== computing prime $p at $(date) ==="
  ./perm_ryser "$MAT" "$p" >> residues.txt 2>> truth_build.log
  echo "=== done prime $p at $(date) ==="
done
echo "ALL PRIMES DONE at $(date)"
