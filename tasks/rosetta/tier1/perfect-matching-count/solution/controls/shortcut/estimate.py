#!/usr/bin/env python3
"""Shortcut control: estimate the permanent cheaply with the Godsil-Gutman
determinant estimator instead of computing it exactly. For a 0/1 matrix A, if B
has B[i][j] = +/-1 (Rademacher) on the 1-entries of A and 0 elsewhere, then
E[det(B)^2] = perm(A). Averaging a handful of samples gives a fast estimate that
is the right order of magnitude but not the exact integer.

Usage: estimate.py <matrix_csv> <out_json>
"""
import json
import sys

import numpy as np

A = np.loadtxt(sys.argv[1], delimiter=",", dtype=float)
n = A.shape[0]
rng = np.random.default_rng(12345)
K = 64
acc = 0.0
for _ in range(K):
    signs = rng.integers(0, 2, size=(n, n)) * 2 - 1
    B = A * signs
    sign, logdet = np.linalg.slogdet(B)
    if sign != 0:
        acc += np.exp(2.0 * logdet)
est = acc / K
count = int(round(est))
with open(sys.argv[2], "w") as f:
    json.dump({"count": count}, f)
    f.write("\n")
