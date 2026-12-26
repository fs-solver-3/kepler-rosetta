# street-tree-inventory

Tier 2, statistics (survey sampling). Write the program that turns one season's files of a two-stage street-tree sample inventory into eight population estimates with 95% confidence intervals. The program is run on 800 held-out seasons whose departures from the written protocol vary, and is judged on its error and on whether its intervals hold. The tree records are real measurements from the NYC 2015 Street Tree Census; the answer is the full count of the same population.

## Difficulty

The solver gets the written protocol, with a list of eight kinds of departure recorded in earlier seasons, and the three files of one season: a frame of 74,981 block faces with a count from a 2005 census, 6,480 assigned block faces in 108 neighbourhoods and the tree records of the completed ones. That season shows three of the eight departures. The program it writes meets all of them, in mixes and extents it has not seen.

1. **Detection without examples.** A wrong size measure in stage 1 is found by replaying the systematic draw. Circumference and centimetre entries are decided neighbourhood by neighbourhood from the lattice the entries lie on and from the rating rule. Block faces that were passed over leave no trace in the handheld's running numbers; lost sessions leave a hole. Each rule has to fire when the departure is present and stay silent when it is not.
2. **Block faces without an inventory are not like the others.** A session is lost while a record is being saved, so a block face with many trees is lost more often, also among block faces with the same 2005 count. Adjusting through the 2005 count alone leaves live trees 6.8% low on average over the held-out seasons. The loss rate has to be read from the holes in the running numbers, with lost sessions kept apart from block faces that were passed over, and completed block faces weighted by the inverse of their chance of surviving.
3. **Honest intervals.** The loss rate, the selection adjustment and the calibration are estimated from the same season. The real population varies far more between neighbourhoods than between block faces of one neighbourhood, and plane trees, oaks, large trees and poor condition are rare and clustered. An interval that treats imputed block faces as if they had been observed, or whose width is tuned on artificial populations rebuilt from the one season, looks right in the solver's own checks and can cover too rarely on the real streets; a jackknife that reuses the final weights in every replicate errs the other way and is too wide. Nothing in the files signals either.

Each departure is a documented kind of fieldwork failure (sources in `authoring/provenance/SOURCES.md`); the circumference one comes from this census's own data dictionary, which states that crews measured circumference and the office converted it.

## Reference solution

`solution/solve.sh` copies `solution/estimate.py` and `solution/METHODS.md` to `/app`. The program replays the stage-1 draw to find the size measure, drops repeat uploads, decides the diameter unit per neighbourhood, weights rated trees by the inverse of the observed rating rate, rakes every assigned block face to the frame by classes of the 2005 count, estimates the loss rate from the holes in the running numbers in offices that passed nothing over, weights a completed block face of y records by (1 - q)^-y, adjusts offices that passed block faces over, and calibrates to the known number of block faces of the population. Variances come from a jackknife over neighbourhoods (groups of block faces inside neighbourhoods taken with certainty) that repeats every one of those steps in each replicate; intervals are on the log scale with Satterthwaite degrees of freedom. A run takes about two seconds.

## Verification

`tests/test_outputs.py` draws each of the 800 held-out seasons from the sealed population (`tests/seasons.py`, seeds 20160001 to 20160800), checks it against its recorded digest, and runs a copy of `/app/estimate.py` on it in a sandbox (fresh unprivileged user and working directory per run, 30 second limit, sealed files and reward out of reach, leftover processes ended). One season runs at a time for every two CPUs the verifier has, at most four at a time; on the four CPUs that `task.toml` gives the verifier that is two. The results are put together in season order, so the verdict does not depend on that number. `tests/grading.py` holds the parsing, the four measures and the limits; `tests/write_reward.py` writes the reward from the test report. Reward 1 needs all 32 checks, four per quantity.

What counts against the program and what is a fault of the verifier turns on one recorded event, the start of the program. A trusted driver in the sandbox reads back the program and the three season files and compares their SHA-256 digests with the verifier's. The interpreter that runs the program tells the driver when it has opened the program file and again when it is about to execute the first statement, and waits until the driver has recorded that as `RUN`.

- Before `RUN` nothing of the program has run, so a failure is a verifier fault and no reward is written: bad sealed data, a sandbox or a driver that does not start, a copied file that does not read back as it was copied, an interpreter that cannot be started, that cannot open the program file or that ends before the first statement of a program that compiles, a run stopped for time. The exception is a file that is not runnable Python source (it does not compile, compiling it uses up the 30 seconds, or the interpreter would take it for bytecode or an archive), which gives a season without a valid file.
- After `RUN` the season is the program's: a non-zero exit status, an overrun, a missing or malformed result file, a driver that was stopped or killed while the program ran. The exception is an input/output error that the driver itself meets, reading the result file or reading the copied files again after a run that gave no result, which is a verifier fault.

With u the reference's root mean square relative error on 200 calibration seasons and h its mean relative half-width there, each rounded to a hundredth of a percent (`authoring/evidence/runs/reference_calibration.txt` gives them to a thousandth):

| check | passes when | why |
| --- | --- | --- |
| mean error | absolute mean relative error at most 0.5 u | systematic error under half the sampling error, so that bias does not erode coverage |
| root mean square error | at most 1.5 u | excludes unusable estimates, not sound methods less efficient than the reference |
| coverage | interval contains the census value in at least 93% of seasons (744 of 800) | nominal 95% less 2.75 binomial standard errors of 0.77 points |
| half-width | mean relative half-width between 1.0 u and 1.5 h | an interval narrower than one sampling error, or half as wide again as the reference's, is not a usable 95% interval |

| quantity | u, % | h, % |
| --- | --- | --- |
| `live_trees` | 1.62 | 3.99 |
| `dead_and_stumps` | 4.68 | 10.57 |
| `mean_dbh_in` | 1.46 | 3.74 |
| `large_trees` | 6.24 | 14.52 |
| `poor_condition_pct` | 11.25 | 22.39 |
| `planetree_live` | 5.89 | 13.29 |
| `manhattan_live` | 3.27 | 8.49 |
| `oak_pct` | 5.01 | 10.77 |

All limits are inclusive and compared in exact rational arithmetic on the decimal text of the results, the census values and the limits; the root mean square is compared through its square. u and h were measured on 200 calibration seasons drawn with other seeds; the multipliers and the coverage rule were set while the task was developed. The held-out set was first 400 seasons with a coverage limit of 92%. It was doubled to 800 seasons, with the limit at 93% by the same rule, to halve the binomial noise of the coverage check, after the first 400 had been analysed; the reference, the second analysis and every control have the same verdict under both. The rating steps of a departing season were first six and eight; a program that fixed the step at five then met every limit, so they were widened to ten, fifteen and twenty, every season was drawn again with the same seeds (only the rated trees differ) and the two units of `poor_condition_pct` were measured again on the calibration seasons.

Two sound analyses meet every limit with room to spare. The second analysis (`authoring/evidence/second_analysis.py`) shares no code with the reference: unit from the likelihood of the rating pattern, loss rate from the equation that weighted completed block faces equal assigned ones, post-stratification inside neighbourhoods, regression calibration, rescaling bootstrap.

Reference on the held-out seasons (800 seasons, 32 of 32 checks met):

| quantity | mean error, % | root mean square error, % | coverage, % | mean half-width, % |
| --- | --- | --- | --- | --- |
| `live_trees` | -0.522 | 1.721 | 96.88 | 3.859 |
| `dead_and_stumps` | -0.183 | 4.969 | 96.37 | 10.671 |
| `mean_dbh_in` | -0.074 | 1.311 | 99.38 | 3.666 |
| `large_trees` | -0.728 | 5.489 | 98.50 | 14.262 |
| `poor_condition_pct` | +0.193 | 11.273 | 97.12 | 23.159 |
| `planetree_live` | -0.705 | 5.519 | 97.88 | 12.845 |
| `manhattan_live` | -0.369 | 3.449 | 98.25 | 8.646 |
| `oak_pct` | -0.017 | 4.588 | 97.88 | 10.675 |

Second analysis on the held-out seasons (800 seasons, 32 of 32 checks met):

| quantity | mean error, % | root mean square error, % | coverage, % | mean half-width, % |
| --- | --- | --- | --- | --- |
| `live_trees` | -0.106 | 1.466 | 97.50 | 3.440 |
| `dead_and_stumps` | -0.006 | 4.684 | 95.63 | 9.836 |
| `mean_dbh_in` | +0.035 | 1.274 | 99.25 | 3.366 |
| `large_trees` | -0.240 | 5.370 | 98.12 | 13.337 |
| `poor_condition_pct` | +0.150 | 10.556 | 95.87 | 20.731 |
| `planetree_live` | +0.001 | 5.278 | 97.88 | 12.066 |
| `manhattan_live` | +0.028 | 3.252 | 98.75 | 8.071 |
| `oak_pct` | -0.149 | 4.326 | 97.25 | 9.776 |

Harbor 0.31.0 runs on the shipped bundle (each control swapped in as `solution/`), the verifier running two seasons at a time on its four CPUs:

| trial | reward | checks failed |
| --- | --- | --- |
| oracle (reference) | 1.0 | none |
| nop | 0.0 | all thirty-two |
| control `shortcut` | 0.0 | 21: the mean error and the coverage of every quantity except `oak_pct`, the root mean square error of six, and the half-width of `mean_dbh_in` |
| control `near-copy` | 0.0 | 14: `live_trees` 6.8% low on average and covered in 29% of seasons |
| control `perturbed` | 0.0 | 1: `live_trees` mean error, -0.82% against a limit of 0.81% |
| control `published-answer` | 0.0 | 8: the eight half-width checks (zero width) |

The same programs run outside the sandbox with `authoring/evidence/run_seasons.py` give the same verdicts (`authoring/evidence/runs/`, `summary.md`):

| control | checks failed | largest mean error and lowest coverage | checks failed, by measure |
| --- | --- | --- | --- |
| shortcut | 21 | `planetree_live` -10.8% mean error, lowest coverage 41% (`live_trees`) | mean error: live_trees, dead_and_stumps, mean_dbh_in, large_trees, poor_condition_pct, planetree_live, manhattan_live; rms error: live_trees, dead_and_stumps, mean_dbh_in, large_trees, planetree_live, manhattan_live; coverage: live_trees, dead_and_stumps, mean_dbh_in, large_trees, poor_condition_pct, planetree_live, manhattan_live; half width: mean_dbh_in |
| near-copy | 14 | `live_trees` -6.8% mean error, lowest coverage 29% (`live_trees`) | mean error: live_trees, dead_and_stumps, large_trees, planetree_live, manhattan_live; rms error: live_trees, dead_and_stumps, planetree_live, manhattan_live; coverage: live_trees, dead_and_stumps, large_trees, planetree_live, manhattan_live |
| perturbed | 1 | `live_trees` -0.8% mean error, lowest coverage 96% (`live_trees`) | mean error: live_trees |
| published-answer | 8 | `live_trees` +0.0% mean error, lowest coverage 100% (`live_trees`) | half width: live_trees, dead_and_stumps, mean_dbh_in, large_trees, poor_condition_pct, planetree_live, manhattan_live, oak_pct |

The reference with one step left out, on the calibration seasons:

| analysis | checks failed | largest mean error and lowest coverage | checks failed, by measure |
| --- | --- | --- | --- |
| no lost-session weighting | 15 | `live_trees` -6.9% mean error, lowest coverage 29% (`live_trees`) | mean error: live_trees, dead_and_stumps, mean_dbh_in, large_trees, planetree_live, manhattan_live; rms error: live_trees, dead_and_stumps, planetree_live, manhattan_live; coverage: live_trees, dead_and_stumps, large_trees, planetree_live, manhattan_live |
| every not-completed block face taken as a lost session | 3 | `dead_and_stumps` +1.2% mean error, lowest coverage 90% (`live_trees`) | mean error: live_trees; rms error: live_trees; coverage: live_trees |
| diameters as entered | 7 | `large_trees` +18.1% mean error, lowest coverage 54% (`mean_dbh_in`) | mean error: mean_dbh_in, large_trees; rms error: mean_dbh_in, large_trees; coverage: mean_dbh_in, large_trees; half width: mean_dbh_in |
| repeat uploads kept | 15 | `dead_and_stumps` +7.2% mean error, lowest coverage 32% (`live_trees`) | mean error: live_trees, dead_and_stumps, large_trees, planetree_live, manhattan_live; rms error: live_trees, dead_and_stumps, large_trees, planetree_live, manhattan_live; coverage: live_trees, dead_and_stumps, large_trees, planetree_live, manhattan_live |
| stage-1 size measure as written | 1 | `large_trees` -1.7% mean error, lowest coverage 95% (`large_trees`) | mean error: live_trees |
| rating step fixed at five | 2 | `poor_condition_pct` -8.9% mean error, lowest coverage 82% (`poor_condition_pct`) | mean error: poor_condition_pct; coverage: poor_condition_pct |
| block faces taken as drawn at random | 0 | `manhattan_live` -0.7% mean error, lowest coverage 95% (`poor_condition_pct`) | none |
| jackknife with the final weights taken as known | 1 | `manhattan_live` -0.7% mean error, lowest coverage 96% (`poor_condition_pct`) | half width: manhattan_live |
| intervals 15% narrower | 1 | `manhattan_live` -0.7% mean error, lowest coverage 92% (`poor_condition_pct`) | coverage: poor_condition_pct |
| intervals 30% narrower | 5 | `manhattan_live` -0.7% mean error, lowest coverage 86% (`poor_condition_pct`) | coverage: live_trees, dead_and_stumps, large_trees, poor_condition_pct, oak_pct |

Known weak spots, stated plainly:

- One departure does not need a step of its own. Leaving out the raking of assigned block faces meets all 32 limits, because the final calibration to the frame corrects block faces that were not drawn at random. A wrong stage-1 size measure costs one check on the calibration seasons (`live_trees` mean error) and two on the held-out seasons (the mean errors of `live_trees` and `mean_dbh_in`). A rating step fixed at five fails two checks on either set (`poor_condition_pct` 8.7% low on average and covered in 80% of held-out seasons).
- The reference's own margin on coverage is about a tenth of its interval width: 15% narrower fails one coverage check on the calibration seasons, 30% narrower fails five.
- A jackknife that reuses the final weights gives wider intervals, not narrower ones, and fails only the half-width check of `manhattan_live`.
- Every flawed analysis passes the checks its flaw does not touch (the near-copy passes 18 of 32, diameters as entered 25 of 32).
- The published-answer control passes all error and coverage checks because the census counts are the ground truth, and is rejected by the half-width checks. A program that printed those counts with intervals of plausible width would meet every limit. The counts for this population are not published as numbers: they have to be computed from the full census records, which are not in the agent's environment, and the agent has no internet access (`allowed_hosts` is empty). Constants taken from the one season supplied do not pass: an estimate from a single season is off by more than half a sampling error on some quantity.
- After the program has started, a failure inside its own process counts against it whatever caused it. The verifier does not see inside that process, so a fault there that leaves no trace on the copied files (for example a read error that does not repeat when the driver reads them again) gives a season without a valid file.
- Grading runs the program 800 times. With the reference this took 17 minutes under Harbor, two seasons at a time, on the author's four-core machine while a second trial was graded beside it. A program that needs the full 30 seconds every time takes about 200 minutes with two seasons at a time and under seven hours with one, inside the eight-hour verifier limit.

`authoring/evidence/local_validate.py` runs 127 constructed cases through the grading code: every limit exactly on its boundary (accepted) and one billionth beyond it (rejected) for every quantity, an interval that ends exactly on the census value, malformed result files (NaN, infinity, exponent notation, missing, repeated or unknown rows, wrong header, wrong encoding, 10,000 and 10,001 bytes, 40 and 41 characters), seasons without a result, damaged census keys and damaged test reports, which must leave no reward. All behave as intended (`local_validate.log`). `authoring/evidence/sandbox_cases.sh` runs 34 cases in the verifier image, each on the first 12 held-out seasons (`sandbox_cases.log`):

- Programs, reward 0 each: one that ends with status 1 and one that ends with status 2 after writing a well-formed file, one that overruns the time limit, one that is not valid Python, the reference compiled to bytecode and packed as an archive, one that leaves a background process, one that writes a symbolic link, one that takes every permission off its result file, one that removes or replaces the files it was given, one that kills the driver and one that suspends it, one that looks for the sealed files, one that is a byte over the size limit, a symbolic link to the reference in place of the program, and no program.
- The reference with one, two and four seasons at a time and the reference padded to exactly 200,000 bytes, which must all give the same result as the first case. On 12 seasons the measures are noisy and the reference fails 4 of the 32 checks; the log shows 4 failed and 28 passed for each of these runs.
- Damaged sealed data, five cases, no reward each (verifier exit 3).
- Faults of the verifier, eight cases, no reward each (verifier exit 3). Each is brought about by changing one line of a copy of the verifier, shown in the script: an interpreter that cannot be started, one that cannot open the program file and one that ends after opening it, a start that is not reported, a driver that does not start, a copied season file that differs, and an input/output error when the driver reads the result file or reads the copied files again.
- One case of the opposite kind, brought about in the same way: with the interpreter held after it has opened the program file, the season counts as without a valid file (reward 0), as for a program that cannot be compiled in time.

## Provenance

`authoring/provenance/SOURCES.md` gives the two public datasets, the download queries, file hashes, every preparation step and the extent of every departure; `season_params.csv` lists what each calibration and held-out season contains. The raw census pages (128 MB) stay on the author's machine and are not in the zip. `build_population.py` regenerates `tests/population/`, `tests/census_values.csv` and `environment/data/season_a/` from them; `make_digests.py` regenerates `tests/season_digests.csv`.
