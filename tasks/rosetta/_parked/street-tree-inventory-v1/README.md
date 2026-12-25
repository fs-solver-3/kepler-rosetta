# street-tree-inventory

Tier 2, statistics (survey sampling). Estimate eight population quantities of a city's street trees, with 95% confidence intervals, from an unaudited two-stage sample inventory whose fieldwork departed from the written protocol. The tree records are real measurements from the NYC 2015 Street Tree Census; the answer is the full count of the same population.

## Difficulty

The solver gets a frame of 75,054 block faces with an auxiliary count from a 2005 census, 6,480 assigned block faces in 108 neighbourhoods, 33,635 tree rows from the 5,433 completed block faces, and the written protocol. The brief says the files are unscreened and that nobody checked whether the central office, the field offices and the crews followed the protocol. It does not say what went wrong:

1. Neighbourhoods were drawn proportional to their number of block faces, not to the 2005 tree count the protocol names. Replaying the systematic draw shows that the written size measure cannot produce the sample and the block-face count can.
2. The records of 435 completed block faces (8%) appear twice, the copies under identifiers from 800001. Left in, live trees are about 3.5 sampling SDs high.
3. Block faces without an inventory are the densely planted ones (completion falls from 96% to 35% with the 2005 count).
4. In 32 of the 108 neighbourhoods the office favoured sparsely planted block faces instead of drawing at random. The textbook nonresponse adjustment among assigned block faces does not see this and leaves live trees about 3 SDs low.
5. In six neighbourhoods the diameter column holds circumference. Following the protocol's "above 60 in is a recording error" rule keeps the inflated entries below 60 and puts mean diameter about 5 SDs and large trees about 3 SDs high.
6. Condition is rated for all large trees and one in five of the rest; an unweighted percentage is about 2.5 SDs low, and the weights depend on the corrected diameters.
7. Variances must be computed between neighbourhoods and carry the adjustment; independent-draw intervals are up to four times too narrow.

Each departure is a documented kind of fieldwork failure (sources in `authoring/provenance/SOURCES.md`); the circumference one comes from this census's own data dictionary, which states that crews measured circumference and the office converted it.

## Reference solution

`solution/solve.sh` runs `solution/analyze.py` and copies `solution/METHODS.md`. The reference replays the stage-1 draw to find the size measure that reproduces the sample, sets aside repeat uploads, drops the nominal stage-2 fraction and rakes completed block faces to the frame's block-face counts (neighbourhood by coarse 2005-count class, borough by fine class, citywide classes for the densest block faces), detects circumference neighbourhoods from the share of entries of the form round(pi k) and converts them, weights ratings by the inverse rating rate, and gets intervals from a stratified delete-one jackknife that repeats the calibration. It runs in under a minute.

## Verification

`tests/test_outputs.py` runs sixteen named checks, two per quantity, against the full-count values in `tests/census_values.csv`; `tests/grading.py` holds the parsing and the limits, `tests/write_reward.py` writes the reward from the CTRF report. Reward 1 needs all sixteen.

- Estimate check: absolute relative error at most 2.5 sampling SDs of the reference estimator.
- Interval check: the interval contains the census value and its relative half-width is between 1.0 and 8.0 sampling SDs.
- All limits are inclusive and are compared in exact rational arithmetic on the decimal text, so a value exactly on a limit is accepted whatever its binary representation.

Sampling SDs come from 240 replays of the whole fieldwork, departures included, on the full census (`authoring/evidence/replicate_design.py`, `summary.txt`).

| analysis | bias, in SD (largest over quantities) | all sixteen checks met, share of 240 samples |
| --- | --- | --- |
| reference | 0.33 | 71.3% |
| second analysis (independent detectors, tilting calibration) | 0.22 | 68.8% |
| protocol taken at its word for stage 2 | 3.2 | 6.7% |
| completed block faces scaled up per neighbourhood | 6.3 | 0% |
| repeat uploads kept | 3.5 | 13.8% |
| diameters used as entered | 4.7 | 4.2% |
| unweighted ratings | 2.6 | 12.9% |
| stage-1 size measure as written | 1.7 | 51.2% |
| expansion of completed block faces, independent-draw intervals | 3.6 | 0% |

Only the shipped sample is graded. Its seed was chosen by a fixed rule (first seed from 20151231 on which both valid analyses are within 1 SD on all eight quantities; seed 20151239, the ninth tried), because a first version without the rule rejected three correct analyses on sampling luck alone. Details: `authoring/provenance/SOURCES.md`, `select_seed.log`.

Harbor 0.31.0 runs on the shipped bundle (each control swapped in as `solution/`):

| trial | reward | checks failed |
| --- | --- | --- |
| oracle (reference) | 1.0 | none |
| nop | 0.0 | all sixteen |
| control `shortcut` | 0.0 | 7, among them live_trees estimate (-9.3%) |
| control `near-copy` | 0.0 | live_trees estimate and interval (-8.4%) |
| control `perturbed` | 0.0 | live_trees estimate only (-5.30% against a limit of 5.25%) |
| control `published-answer` | 0.0 | the eight interval checks (zero width) |

`authoring/evidence/local_validate.py` adds 40 cases run through the same pytest files with the pinned versions: the second analysis (reward 1), five incomplete analyses, values exactly on each inclusive limit (accepted) and one millionth beyond it (rejected), malformed files (NaN, inf, exponent notation, missing, repeated or extra rows, wrong encoding, 10,000 and 10,001 bytes) and four damaged keys, which must leave no reward. All behave as intended (`local_validate.log`). `authoring/evidence/docker_validate.sh` repeats the six trials with plain docker.

Reference on the shipped sample, percent of the census value:

| quantity | error | error limit | half-width | accepted half-width |
| --- | --- | --- | --- | --- |
| live_trees | -1.28 | 5.25 | 4.69 | 2.10 to 16.80 |
| dead_and_stumps | -0.96 | 12.52 | 10.32 | 5.01 to 40.08 |
| mean_dbh_in | -0.29 | 3.60 | 3.99 | 1.44 to 11.52 |
| large_trees | -2.76 | 17.55 | 15.37 | 7.02 to 56.16 |
| poor_condition_pct | -5.26 | 18.40 | 14.11 | 7.36 to 58.88 |
| planetree_live | 2.40 | 14.68 | 14.59 | 5.87 to 46.96 |
| manhattan_live | 0.36 | 13.78 | 11.07 | 5.51 to 44.08 |
| oak_pct | 3.65 | 12.40 | 12.30 | 4.96 to 39.68 |

Known weak spots, stated plainly:

- The stage-1 mix-up alone is not rejected on the shipped sample: an analysis that corrects everything else but uses the written size measure passes all sixteen checks there (1.3 SD high on live trees), as it does on about half of replicate samples. It matters only in combination with another uncorrected error.
- Every other flawed analysis passes the checks its flaw does not touch (the near-copy passes 14 of 16).
- The published-answer control passes all estimate checks because the published table is the ground truth, and is rejected by the interval checks. The agent has no internet access (`allowed_hosts` is empty), so the table cannot be fetched during a run.

## Provenance

`authoring/provenance/SOURCES.md` gives the two public datasets, the download queries, file hashes, every preparation step and the seed rule; `defects.json` lists the neighbourhoods that carry each departure. The raw census pages (128 MB) stay on the author's machine and are not in the zip. `authoring/provenance/make_inputs.py 20151239` regenerates `environment/data/*.csv` and `tests/census_values.csv` from them.
