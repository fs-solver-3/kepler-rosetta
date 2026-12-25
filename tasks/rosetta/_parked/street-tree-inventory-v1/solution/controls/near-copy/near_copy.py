"""Near copy of the reference: one step changed.

The written protocol is taken at its word for stage 2. Each neighbourhood's
assigned block faces are treated as a simple random sample of its frame, so
the calibration targets are built from the assigned block faces scaled by
(frame block faces / assigned block faces) instead of from the frame itself.
Completion is still adjusted for by 2005-count class and the circumference
entries are still converted. Everything else is analyze.py.
"""
import sys

import numpy as np
import pandas as pd

import analyze

frame_calibration = analyze.calibration


def assigned_calibration(frame, blocks, psu):
    bl_nta, prob, size, margins = frame_calibration(frame, blocks, psu)
    sample = pd.read_csv(f"{sys.argv[1]}/sample_blocks.csv")
    ntas = list(pd.unique(blocks.nta))
    nta_id = {n: i for i, n in enumerate(ntas)}
    asg = sample.merge(frame[["block_id", "trees_2005"]], on="block_id")
    a_nta = asg.nta.map(nta_id).to_numpy()
    n_asg = np.bincount(a_nta, minlength=len(ntas))
    cell_bl, target = margins[1]
    boroughs = list(pd.unique(blocks.borough))
    a_cls = pd.cut(asg.trees_2005, analyze.FINE_EDGES, labels=False).to_numpy()
    b_cls = pd.cut(blocks.trees_2005, analyze.FINE_EDGES, labels=False).to_numpy()
    lookup = {(boroughs.index(b), cl): c for c, cl, b in zip(cell_bl, b_cls, blocks.borough)}
    cell_a = np.empty(len(asg), dtype=int)
    for i, (b, cl) in enumerate(zip(asg.borough, a_cls)):
        b = boroughs.index(b)
        cell_a[i] = lookup[(b, cl)] if (b, cl) in lookup else min(
            (abs(c2 - cl), c) for (b2, c2), c in lookup.items() if b2 == b)[1]
    fine = np.zeros_like(target)
    np.add.at(fine, (a_nta, cell_a), (size / n_asg)[a_nta])
    per_nta = np.zeros((len(ntas), len(ntas)))
    per_nta[np.arange(len(ntas)), np.arange(len(ntas))] = size
    return bl_nta, prob, size, [(cell_bl, fine), (bl_nta, per_nta)]


analyze.calibration = assigned_calibration
analyze.main(sys.argv[1], sys.argv[2])
