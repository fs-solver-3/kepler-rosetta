# Methods

`estimate.py` screens a season's files for the recorded departures, turns the tree records into block-face
totals, predicts every block face of the frame with a model fitted to the sample, and sums. The results
it finds about a season are printed to stderr. Nothing in it is specific to `season_a` except the choices
of model form and interval widening, which were made using that season's data.

## 1. Checks against the protocol, and what each one leads to

| departure | how it is decided | what the program does |
|---|---|---|
| 1 size in stage 1 | For each borough, the certainty rule is applied and we ask whether one random start reproduces the selected list, with size = sum of `trees_2005` and with size = number of block faces | Diagnostic only. The estimator does not use stage-1 probabilities; it conditions on the 2005 counts and neighbourhood averages that drive selection under either size |
| 2 draw favours few-tree faces | z-score of the mean within-neighbourhood rank of `trees_2005` of the drawn faces (reported if z < -3) | No switch: every neighbourhood is estimated conditional on `trees_2005`, which is valid with or without the departure |
| 3 faces passed over | A run of `not_completed` faces between two completed ones with **no** gap in the handheld's running numbers | Treated as missing given `trees_2005`: predicted from the model, contributing no data |
| 4 lost sessions | A run of `not_completed` faces **with** a gap; the gap is the number of records the lost session(s) had used | Section 3 |
| 5 double upload | Repeated `block_id` + `tree_id` | Second copy set aside, before anything else |
| 6, 7 circumference / centimetres | Per neighbourhood, likelihood of the ratings under each unit: all live trees with converted diameter 18-60 should be rated, the others only at the systematic rate. The diameter distribution adds a weak term, and the prior slightly favours inches | Every entry of the neighbourhood is divided by pi or 2.54 and rounded to whole inches |
| 8 rating interval | Spacing of rated trees in the reconstructed list of other trees (reported) | Weight = other live trees / rated other live trees, so any interval is handled |

If a neighbourhood has a certain pass-over, its other `not_completed` faces that share a gap, or that
follow the last completed face, are ambiguous. They get a probability of having been passed over, from a
logistic curve in the 2005 rank and the likelihood of the gap, and count as data only with the
complementary weight. In neighbourhoods without a certain pass-over all are taken as lost.

Other records: after unit conversion, live trees with diameter 0 or > 60 in stay in all counts of live
trees but are left out of `mean_dbh_in` and `large_trees`. Blank species counts as a live tree, not as
oak or planetree. No other record is altered or dropped.

## 2. Denominators

* `mean_dbh_in`: estimated number of live trees with corrected diameter 1-60 in.
* `poor_condition_pct`: estimated number of all live trees. Trees of 18-60 in and the others are weighted
  separately to all live trees of their group; unrated trees are represented by the rated ones of their group.
* `oak_pct`: estimated number of all live trees, including those with no species.

## 3. Block faces without an inventory

A session freezes while a record is being saved, so long sessions are lost more often: completed faces
under-represent faces with many trees, even at equal `trees_2005`. The loss rate per record is
(lost sessions) / (records completed + records used in gaps), with empirical-Bayes smoothing by
neighbourhood. A completed face with m records gets donor weight 1/(1-rate)^m. A lost session that had
used g records belongs to a face with at least g records; its totals are the weighted mean of completed
donor faces with at least g records and similar predicted size, favouring the same neighbourhood, then
the same borough. If l sessions share a gap, all splits of the gap are averaged over. After the last
completed face no gap is visible, and only the fact of the loss is used.

## 4. Estimator

1. For each quantity, a log-linear (quasi-Poisson) regression of block totals on classes of `trees_2005`,
   borough, 2005 counts of faces with nearby `block_id`, and the neighbourhood's mean 2005 count
   gives a prediction for all 74,981 faces.
2. Within each borough, neighbourhood ratios observed/predicted are shrunk to the borough ratio according
   to the estimated between-neighbourhood variance (BLUP). Unsampled neighbourhoods get the borough ratio.
3. Total = sampled totals + predictions for everything else. Percentages and the mean are ratios of totals.

## 5. Intervals

The variance is the model's prediction variance: neighbourhood effects, block-face residuals, the borough
ratio, and unsampled faces; lost sessions count as partial information. Ratios are linearised.
Intervals are estimate +/- 1.96 x SE x a factor, on a log scale for dead_and_stumps, large_trees,
planetree_live, poor_condition_pct and oak_pct. The factor (1.10 live_trees, 1.14 manhattan_live, 1.22 others)
covers terms left out (regression coefficients, donor choice, loss rate) and was set by simulation.

**Simulation.** Four artificial populations were built on the real frame by resampling season_a's completed
faces, and seasons with random mixtures of all eight departures were drawn from them. With the first,
narrower intervals (factor 1.04), coverage averaged about 0.92 over six scenarios of 100 seasons; the
factors above were chosen from these. With the final program, over 200 mixed seasons (seeds 0-99 had also been
used in the calibration; 100-199 had not):

| quantity | bias % | RMSE % | mean half-width % | coverage, all 200 | coverage, 100 new |
|---|---|---|---|---|---|
| live_trees | -0.25 | 1.10 | 2.37 | 0.98 | 1.00 |
| dead_and_stumps | -0.06 | 4.10 | 8.43 | 0.95 | 0.96 |
| mean_dbh_in | 0.10 | 1.17 | 2.30 | 0.94 | 0.93 |
| large_trees | -0.14 | 4.84 | 9.41 | 0.94 | 0.91 |
| poor_condition_pct | -0.35 | 7.37 | 14.62 | 0.94 | 0.94 |
| planetree_live | -0.79 | 4.68 | 9.42 | 0.96 | 0.97 |
| manhattan_live | -0.87 | 2.76 | 6.06 | 0.96 | 0.94 |
| oak_pct | -0.09 | 4.06 | 7.86 | 0.94 | 0.95 |

Seasons with about 40% of neighbourhoods in wrong units gave the same summary results as the same seasons in inches.

## 6. season_a

**Observed**

* 6,480 assigned faces in 108 neighbourhoods; 5,533 completed, 947 not.
* 2,002 records on 332 faces are exact repeats (same `tree_id`); 32,837 of 34,839 remain.
* The neighbourhood selection cannot be produced with size = sum of `trees_2005` in any of the five boroughs,
  and can with size = number of block faces in all five.
* Every one of the 919 `not_completed` faces lying before a completed face sits beside a gap, no gap is
  smaller than the number of faces beside it, and no gap occurs elsewhere. The other 28 follow the last
  completed face. The gaps hold 4,906 records.
* All 6,024 live trees entered as 18-60 in are rated; the rated others are exactly every fifth (5,039 of 5,039 spacings).
* 16 live trees have a diameter of 0 (9) or above 60 in (7).
* No neighbourhood has a rank z-score below -3 (the lowest is about -2.7 among 108).

**Inferred**

* Departure 1 is present (selection check). Departure 5 is present (repeated identifiers).
* Departure 4 is present throughout. The loss rate is 2.5% per record; it fits a common rate
  (dispersion chi-square 124 for 108 neighbourhoods), and the gap lengths fall off as that rate predicts.
  Correcting for it raises the mean records per face in every class of `trees_2005` (e.g. 4.34 to 4.78 where it is 0).
* Departures 3, 6, 7 and 8 are absent (gaps, ratings of 18-60 in entries, spacing of five).
* No evidence of departure 2.

**Not settled by the files**

* Whether the 28 trailing faces were lost or passed over (taken as lost).
* A mild preference for few-tree faces in a few offices; z of -2.7 is compatible with chance.
* The true size of any lost face; only a lower limit is known.
* The true diameters of the 16 error records, and the species of unidentified trees.

| quantity | estimate | 95% CI |
|---|---|---|
| live_trees | 463,224 | 453,048 - 473,399 |
| dead_and_stumps | 23,378 | 21,649 - 25,244 |
| mean_dbh_in | 11.07 | 10.83 - 11.31 |
| large_trees | 41,887 | 38,433 - 45,653 |
| poor_condition_pct | 4.47 | 3.93 - 5.08 |
| planetree_live | 57,266 | 52,552 - 62,402 |
| manhattan_live | 61,650 | 58,156 - 65,143 |
| oak_pct | 12.54 | 11.67 - 13.48 |

## 7. Limitations

* The estimator is model-based. If unsampled neighbourhoods differ from sampled ones in ways unrelated to
  the 2005 counts, borough and neighbourhood averages, it is biased. It also assumes that departures 2 and 3
  depend on `trees_2005` only.
* The loss correction assumes a constant loss probability per record within a neighbourhood.
* The simulated populations come from season_a itself, and the forms of departures 2 and 3 in them are my
  guesses, so the coverage in real seasons may differ from the table. In the most extreme scenario (half
  the offices passing faces over plus heavy loss) biases were -0.8% for live_trees and
  -1.8% for manhattan_live and for poor_condition_pct.
* A neighbourhood with very few live trees gives little evidence on its unit and defaults to inches.
* Neighbourhoods are treated as independent; the joint probabilities of the systematic selection are not used.
