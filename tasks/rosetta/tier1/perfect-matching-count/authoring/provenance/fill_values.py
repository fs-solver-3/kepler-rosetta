#!/usr/bin/env python3
"""Write the certified permanent into every file of the bundle that carries it.

Usage: fill_values.py <permanent>

The integer must be the "PERMANENT <int>" value printed by combine_u128.py
(which certifies exactness and checks the independent residues). This script
re-checks it against residues.txt and then writes:

  tests/truth.json                       {"count": P}        sealed answer key
  solution/answer_value.txt              P                   reference output
  solution/controls/perturbed/value.txt  P + 1               closest wrong integer
  solution/controls/near-copy/value.txt  P mod 2^64          64-bit-accumulator slip
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TASK = HERE.parent.parent

P = int(sys.argv[1])
assert P > 0

residues = HERE / "residues.txt"
checked = 0
if residues.exists():
    for line in residues.read_text().splitlines():
        p = line.split()
        if len(p) == 2:
            prime, res = int(p[0]), int(p[1])
            assert P % prime == res, f"permanent disagrees with residue mod {prime}"
            checked += 1
print(f"residue checks passed: {checked}")

near_copy = P % (1 << 64)
assert near_copy != P, "permanent fits in 64 bits; the 64-bit slip would not be wrong"
perturbed = P + 1

(TASK / "tests" / "truth.json").write_text(json.dumps({"count": P}) + "\n")
(TASK / "solution" / "answer_value.txt").write_text(f"{P}\n")
(TASK / "solution" / "controls" / "perturbed" / "value.txt").write_text(f"{perturbed}\n")
(TASK / "solution" / "controls" / "near-copy" / "value.txt").write_text(f"{near_copy}\n")
print(f"P          = {P}  ({len(str(P))} digits, {P.bit_length()} bits)")
print(f"perturbed  = {perturbed}")
print(f"near-copy  = {near_copy}")
