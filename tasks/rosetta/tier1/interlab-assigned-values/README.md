# interlab-assigned-values

Tier 1 (synthetic inputs). Domain: math-and-scientific-ml. Field: statistics.

Assign a true-value estimate and a 90% interval to each of 1,032 ring-trial measurands from 10,572 unscreened laboratory reports. Laboratory calibrations jump and drift, some batches are circulated more than once, and the 48 reference materials are spiked while every other material is naturally incurred.

## Difficulty

The inputs are synthetic (simulator in `authoring/provenance/generate.py`, seed 73519). The solver has to make linked decisions that the brief describes only through laboratory practice:

- results for one material are not exchangeable, because a calibration error is shared across a laboratory's results in a round;
- laboratory biases do not average to zero, so the consensus is not the truth and the scale must come from the reference materials, which stop after round 6;
- calibrations jump at unrecorded rounds and drift in between, with a drift common to most laboratories that only the repeated batches can identify;
- solvent-extraction laboratories recover spiked and naturally incurred analyte differently, so a calibration that checks out perfectly on the reference materials is biased by about 1.7% on everything else;
- reported standard deviations have 1 to 5 degrees of freedom and omit a laboratory-by-material effect;
- about 2% of results are gross errors, some by a factor of ten;
- intervals must include the uncertainty of all estimated calibration terms.

Leaving out any one of the drift, the change points, the method term or the anchoring fails the task.

## Reference solution

`solution/solve.sh` runs `solution/analyze.py` and copies `solution/METHODS.md`. The analysis is a log-scale model with a calibration offset per laboratory and segment, a drift per laboratory, a recovery deficit for solvent extraction on incurred materials, and one true value per batch, anchored on the reference values: pooled repeatability, weighted least squares with the batch effects eliminated, gross-error rejection against bias-corrected medians, a greedy change-point search, and intervals from the full covariance. It runs in a few seconds.

Controls in `solution/controls/`:

| control | what it does | checks it fails |
| --- | --- | --- |
| `shortcut` | per-material median with MAD interval | coverage, interval score, RMS error |
| `near-copy` | reference with the extraction-method term dropped | coverage, interval score, RMS error |
| `perturbed` | reference outputs multiplied by 1.0040 | coverage (820 of 1,032; limit 826) |

## Verification

`tests/test.sh` runs `tests/test_outputs.py` and writes the reward from the CTRF report with `tests/write_reward.py`. Ground truth is the generator's true mass fractions in `tests/truth.csv`. Three checks, all required: number of intervals covering the truth, mean interval score on the log scale, and RMS log error. A missing or malformed file scores 0; a damaged answer key or an unreadable submission stops grading without a reward. The methods file is not read.

The limits were set between two valid analyses (the reference and `authoring/evidence/alt_method.py`, which reuses the reference routines with different variance, rejection and change-point choices) and the nearest flawed analyses, using the shipped data and four fresh draws. Numbers are in `authoring/evidence/method_study.log`; a Docker-free rehearsal of the verifier on the reference, the controls and 17 further cases (malformed files, damaged answer key, tampered report) is in `authoring/evidence/local_validate.log`.

To regenerate the inputs and the answer key: `python authoring/provenance/generate.py .` (add a seed to write a fresh draw under `authoring/evidence/replicates/`).
