# METHODS

`estimate.py <season_dir> <out.csv>` reads one season's three files, tests them against each
recorded departure from the protocol, corrects what can be corrected, and writes eight estimates with
95% intervals. It uses only the season's own files. No tree data, totals or estimates from season_a are stored
in it. Constants tuned on simulations built from season_a are listed under "Limitations".

## 1. Checks and corrections

| departure | how it is detected | what is done |
| --- | --- | --- |
| 1 stage-1 size | For each borough the certainty rule and the systematic draw are replayed with `trees_2005` and with block-face counts as size. The share of random starts that gives exactly the observed set is computed, and the logs are added over boroughs (one script served all). | Inclusion probabilities come from the better-supported size. If no start reproduces a set, a penalised fit score decides. |
| 2 favouring small block faces | Rank test per neighbourhood of `trees_2005` of assigned against all block faces (z). Flagged if z < -2.8, or z < -1.5 when over 10% of neighbourhoods have z < -2.5. | Selection weights, section 3. |
| 3 passed-over block faces | No session means no running numbers used. Between two completed block faces, k `not_completed` ones with fewer than k missing numbers include at least one passed over. An EM fit gives each one a probability of being passed over, with a logistic model in log(1+`trees_2005`). | Treated as missing given `trees_2005`: excluded from the respondents and covered by the curve and selection weights. |
| 4 lost sessions | Missing running numbers. The gap says at which record the session was lost. | Section 2. |
| 5 double upload | Repeated (`block_id`, `tree_id`). | One copy kept. |
| 6, 7 circumference / centimetres | Each neighbourhood is scored under inch, cm and circumference. The arborists rate every live tree of *true* diameter 18-60 in, so an unrated entry that would be 18-60 in is strong evidence against that unit. Also used: whether entries fall on the values round(2.54 d) or round(pi d), and a weak prior on typical size. | Entry divided by 2.54 or pi, **rounded to the nearest inch** (unrounded, a 24 in tree entered as 75 would come back as 23.9). |
| 8 rating interval | Not assumed. Weight = other live trees / rated other live trees. | Works for 5, 6, 8 or any interval. |

Records set aside: repeated records; records on block faces not listed as completed; and, for diameter
quantities only, live trees with corrected diameter 0 or above 60 in. The latter still count as live,
and belong to the "other" rating list. An unidentified species counts as live, but as neither plane nor oak.

## 2. Block faces without an inventory

**Lost sessions.** If each saved record has the same risk h of freezing the handheld, block faces with
many trees are lost more often, *even given `trees_2005`*, so the completed ones are too small on
average. h is estimated as losses / records opened, per neighbourhood, shrunk to the season's rate
(gamma-Poisson). Each assigned block face then gets an augmented inverse-probability value:

* completed: observed count / P(survive), minus the expected correction accumulated on the way;
* lost at record g: the expected content given at least g trees, divided by P(survive), less the same correction.

The expected content comes from completed block faces of similar `trees_2005` and the
neighbourhood's composition (leaving out the block face itself when it is completed). Weights are frozen once P(survive) < 0.35;
beyond that the expected content is used directly. When several block faces share one gap, all splits
of it are weighed. The gap after the last completed block face is unknown and is averaged over.

**Passed-over block faces** enter only through `trees_2005`.

## 3. From sample to population

1. For each variable a curve m(`trees_2005`) is fitted (10 classes, borough shapes shrunk to the city
   shape, a scale per neighbourhood).
2. Neighbourhood total = (weighted sum of block values / weighted sum of m) x sum of m over all its
   block faces in the frame. In neighbourhoods flagged for departures 2 or 3 the weights are tilted so
   that the mean of log(1+`trees_2005`) matches the frame, with the tilt limited so that the effective
   sample stays at 35% or more.
3. Borough total = sum(total / inclusion probability) x (frame sum of m) / sum(neighbourhood sum of m /
   inclusion probability). City = sum of boroughs.

Denominators:

* `mean_dbh_in`: estimated live trees with corrected diameter 1-60 in.
* `poor_condition_pct`: **all** estimated live trees, including diameters 0 or above 60. The numerator is Poor trees among
  the 18-60 in trees (all rated, weight 1) plus Poor among the others times the rating weight. The raw
  share among rated trees would over-represent large trees.
* `oak_pct`: all estimated live trees.

## 4. Intervals

Variance = between-neighbourhood part (Hajek form, zero for certainty neighbourhoods) +
within-neighbourhood part (block residuals, finite-population correction, no such correction for the
losses). Ratios use linearisation. Quantiles are Student t with Satterthwaite degrees of freedom.
Intervals are on the log scale for `large_trees`, `planetree_live`, `poor_condition_pct`, `oak_pct`.

Standard errors are multiplied by 1.06 + 0.10 x (share of neighbourhoods flagged for 2 or 3) + 4 x e^2,
where e is the share of the live-tree total lying beyond the largest inventoried `trees_2005` in
flagged neighbourhoods; `planetree_live` has a further 1.12. **These factors are empirical**, set by simulation.

## 5. Season_a

**Observed**

* 6,480 assigned block faces in 108 neighbourhoods, 60 in each; 5,547 completed, 933 not.
* 34,631 rows, of which 1,802 are exact repeats, making up whole second copies of 333 block faces.
  32,829 records remain, 31,243 of them live.
* No random start reproduces the selected neighbourhoods with `trees_2005` as size, in any borough. With
  block-face counts 4-13% of starts do, in every borough. One Staten Island neighbourhood that would be
  certain under `trees_2005` was not selected.
* In all 766 runs of `not_completed` block faces that end at a completed one, at least as many
  numbers are missing as there are block faces. 24 more runs end the neighbourhood, with no gap to see.
* `not_completed` rises from 10% (`trees_2005` = 0) to 34% (above 20).
* All 5,803 live trees entered as 18-60 in are rated. The other 25,440 are rated exactly every fifth.
* 19 live trees have diameter 0 and 10 have more than 60 in.
* Stage-2 rank z-scores: mean 0.16, SD 1.04, minimum -2.1.

**Inferred**

* Departure 1 is present: selection used block-face counts (replay result).
* Departure 5 is present (repeated identifiers).
* Departure 4 is present and accounts for essentially all 933 missing inventories (gaps). The rate is
  about 0.025 per record. Tabulated for runs of a single block face it shows no clear trend up to record 20
  (0.013-0.023), and is lower but imprecise after that. This supports a constant risk.
* Departure 3: no sign (no run with too few missing numbers).
* Departure 2: no sign (z-scores as expected from random draws; none flagged).
* Departures 6 and 7: absent (no unrated entry of 18-60 in; inches beat the other units in all 108
  neighbourhoods by at least 11 log-likelihood units).
* Departure 8: absent (the interval is 5).

| quantity | estimate | 95% interval |
| --- | --- | --- |
| live_trees | 469,647 | 456,751 - 482,543 |
| dead_and_stumps | 22,835 | 21,052 - 24,617 |
| mean_dbh_in | 10.97 | 10.67 - 11.27 |
| large_trees | 40,427 | 36,123 - 45,245 |
| poor_condition_pct | 4.74 | 4.18 - 5.37 |
| planetree_live | 60,448 | 51,674 - 70,711 |
| manhattan_live | 57,856 | 55,259 - 60,454 |
| oak_pct | 12.16 | 11.22 - 13.17 |

**What the files cannot settle**

* The content of lost sessions beyond the record reached, and whether the risk is truly constant for very
  long block faces (few reach 30 records).
* Whether the last missing block faces of a neighbourhood were lost or passed over (inferred from the rest).
* Mild favouring in a single neighbourhood, which looks like chance.
* Errors by crews or raters that leave no trace (miscounts, wrong species, wrong rating).

## 6. Simulation check

A pseudo-population of all 74,981 block faces was built by resampling season_a's block faces, and
seasons with known departures were drawn from it (`work/sim.py`). The delivered version, over 400 seasons with random
mixtures of all departures (10 pseudo-populations):

| quantity | bias % | RMSE % | coverage % | half-width % |
| --- | --- | --- | --- | --- |
| live_trees | 0.0 | 1.6 | 96.0 | 3.6 |
| dead_and_stumps | 0.4 | 4.9 | 95.5 | 9.6 |
| mean_dbh_in | -0.1 | 1.5 | 96.2 | 3.0 |
| large_trees | -0.5 | 6.1 | 95.0 | 12.0 |
| poor_condition_pct | -0.2 | 7.0 | 97.0 | 14.5 |
| planetree_live | -0.6 | 8.4 | 92.5 | 16.2 |
| manhattan_live | -0.3 | 2.9 | 96.5 | 6.5 |
| oak_pct | 0.1 | 4.5 | 96.2 | 9.6 |

The stage-1 size was identified in all 400 seasons, and the units of every neighbourhood in 99.5% of them.

## 7. Limitations

* The simulation borrows season_a's own trees and my guesses about how strong departures 2-4 are. It
  checks the method, not the real population; real coverage may differ. The interval factors, the flag
  thresholds and the weight limits were chosen on such simulations (the table uses fresh seeds).
* **Plane trees with heavy session losses are the weakest case**: in seasons like season_a the
  simulated bias ranged from about 0 to -3% and coverage from 79% to 93% between sets of pseudo-populations. A few block faces hold many planes.
* **Extreme favouring of small block faces cannot be repaired.** With strong favouring in half the offices
  coverage fell to 76-96%. With near-total avoidance of larger block faces everywhere it was 45-99%
  and estimates were biased by up to 17%, although the intervals widen.
* cm and circumference can be confused where few trees are 18-22 in and entries are not exact
  conversions of whole inches (about 1 season in 200 in the simulation, one neighbourhood each).
* If the main analysis fails, a plain expansion estimate with nominal, uncalibrated intervals is written.
  A `trees.csv` without its columns still ends in an error.
* Run time is about 2 s. Tested with Python 3.12 only; 3.13 was not available here.
