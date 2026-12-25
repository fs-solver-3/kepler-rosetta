"""Second valid analysis used to size the hidden limits.

It shares the scientific model of the reference (segment offsets, drift,
extraction deficit on native materials, batches linked, anchoring on the
reference materials) but makes different statistical choices:

  * the reported SDs are ignored; every laboratory gets one total variance
    from the robust spread of its own residuals, and no separate tau;
  * gross errors are rejected at 3.5 instead of 4 standard deviations;
  * change points are accepted at a score statistic of 16 instead of 25.

It is not structurally independent code: it runs the reference routines with
these options. It shows how far a correct analysis moves the three measures
when its tuning choices differ.
"""
import analyze


def analyse(d):
    return analyze.analyse(d, variance="residual", split_threshold=16.0, reject_at=3.5)
