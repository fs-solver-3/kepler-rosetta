# Estimating the street-tree quantities from one season's files

`estimate.py SEASON OUT` reads the three files, checks them against the protocol, corrects
or reweights what the checks show, and writes eight estimates with 95% intervals. It uses only
the season's files. It prints its diagnostics; the numbers in section 5 come from that printout
unless another check is named.

## 1. Checks and decisions

| departure | check | action |
| --- | --- | --- |
| 1. wrong neighbourhood size | For both size measures (sum of `trees_2005`, number of block faces) the certainty rule and the systematic draw are replayed per borough. I compute the share of random starts that give *exactly* the observed neighbourhoods; 0 means impossible. The measure with the larger product over the five boroughs is adopted for all, because one script serves the whole city. | inclusion probabilities use that measure |
| 2. block faces not drawn at random | assigned (and not passed-over) block faces of each neighbourhood are compared with all its block faces: share with a 2005 count of 0, and mean log(1 + 2005 count) | balancing weights (section 3); there is no yes/no decision |
| 3. passed-over block faces | A `not_completed` block face with **no gap** in the handheld's running numbers between the completed ones before and after it never opened a session | removed from the visited sample; the same balancing weights replace them |
| 4. lost sessions | a gap in the running numbers at a `not_completed` block face; its length is the number of records opened, so a lower bound on the block's records | kept as visited, contents imputed (section 3) |
| 5. double upload | repeated (`block_id`, `tree_id`) | one copy kept |
| 6, 7. circumference or centimetres | All trees of 18–60 in are rated, the others only 1 in k. For each neighbourhood the likelihood of the rated/unrated pattern is computed with the entries read as inches, circumference (÷π) and centimetres (÷2.54). Two aids: the typical size compared with the other neighbourhoods, and whether all entries lie on the few whole numbers that converted whole inches can give. | all diameters of the neighbourhood are converted and rounded to whole inches |
| 8. rating interval | spacing of rated trees in the list of other live trees, after de-duplication and unit conversion | the observed interval gives the weight, not the protocol's 5 |

Ambiguity in checks 3 and 4: several adjacent `not_completed` block faces share one gap, and those after the
last completed one show none. If the neighbourhood has no gap-free case they are all taken as
lost. Otherwise the number lost follows the share seen at isolated cases, and those with the
smallest 2005 counts are taken as lost.

## 2. Records corrected or set aside

- Second copies of records: dropped.
- Diameters in converted neighbourhoods: divided by π or 2.54.
- Diameter 0 or above 60 in *after conversion*: the tree stays in all live-tree counts, and is left
  out of `mean_dbh_in` and `large_trees`.
- Nothing else is edited. Dead trees and stumps count only in `dead_and_stumps`.

## 3. From sample to estimates

1. **Lost sessions.** If each record saved carries the same freeze probability p, a block with N
   records survives with probability (1-p)^N, so completed blocks under-represent large ones. p is
   losses / records opened, shrunk by neighbourhood towards the season's rate. The number of records of a lost
   block is the mean over completed blocks with at least as many records as the gap, near in 2005 count,
   mainly from the same borough and neighbourhood, weighted by 1/(1-p)^N. Its composition (live, large,
   species, ...) comes from the neighbourhood's completed blocks weighted by the odds of
   loss, (1-p)^-N - 1 (capped at 3).
2. **Neighbourhood totals.** For each variable a non-negative piecewise-linear curve in the 2005
   count is fitted per borough. The neighbourhood total is the curve summed over *all* its
   block faces, times (weighted sample total)/(weighted curve total). The balancing weights are an
   exponential tilt that brings the sample to the neighbourhood's known 2005 distribution. They
   are damped by the imbalance chance alone would give, and equal 1 when there is none beyond that.
3. **Borough totals.** Curve total over all block faces of the borough, times the ratio of the
   probability-weighted estimated totals to the probability-weighted curve totals of the selected neighbourhoods.
   City totals are sums over boroughs.
4. **Trees without a rating.** Rated trees of 18–60 in have weight 1; a rated tree of the other
   list has weight (list length)/(number rated). If the spacing is irregular, local spacing is
   used. Unrated trees are never treated as not poor.

Denominators: `mean_dbh_in` - estimated live trees with a diameter of 1–60 in;
`poor_condition_pct` and `oak_pct` - all estimated live trees, including those with a diameter error.

## 4. Intervals

Linearised two-stage variance, added over boroughs: between-neighbourhood residuals with factor
(1 - inclusion probability), certainties contributing none; plus within-neighbourhood residuals
divided by the inclusion probability. A completed block counts with its inverse survival probability,
so losses widen the interval. The finite-population factor is not applied to the
poor-condition variable, which also carries the rating subsample. t quantiles use Satterthwaite
degrees of freedom, and intervals are symmetric on the log scale.

The half-width is multiplied by 1.02 + 0.4 × (share passed over) + 0.15 × (variance of the
balancing weights), at most 1.5. **This multiplier is empirical**, chosen from a simulation. I built an artificial
population on the real frame from season A's completed blocks and simulated seasons, with random
mixtures of all eight departures. On 130 fresh mixed seasons with the final program:

| quantity | mean rel. error | RMS rel. error | coverage | mean rel. half-width |
| --- | --- | --- | --- | --- |
| live_trees | -0.000 | 0.018 | 0.92 | 0.034 |
| dead_and_stumps | -0.002 | 0.058 | 0.92 | 0.105 |
| mean_dbh_in | +0.001 | 0.017 | 0.93 | 0.031 |
| large_trees | -0.004 | 0.068 | 0.92 | 0.129 |
| poor_condition_pct | -0.011 | 0.088 | 0.95 | 0.161 |
| planetree_live | -0.013 | 0.074 | 0.92 | 0.139 |
| manhattan_live | -0.009 | 0.031 | 0.97 | 0.061 |
| oak_pct | -0.000 | 0.055 | 0.95 | 0.104 |

With 130 seasons a coverage has a standard error of about 0.02. The average is slightly below 0.95.
The size measure was identified in every simulated season. After the whole-number check was added, a run of 150 mixed seasons had no
neighbourhood with the wrong unit (15 before it, all circumference read as centimetres). The severity
of the simulated departures is my assumption.

## 5. Season A

**Observed**
- 6,480 assigned block faces in 108 neighbourhoods; 5,547 completed, 933 not.
- Size measure: with the sum of `trees_2005`, no borough's selection can be produced by any random start;
  with the number of block faces, all five can.
- 1,802 duplicate rows from 333 block faces, each an identical second copy; 32,829 records remain.
- Every isolated run of `not_completed` block faces before a completed one has a gap (654 single
  cases, 112 runs of several, none without a gap). 36 lie after the last completed block of
  their neighbourhood. Every completed block face has at least one record.
- `not_completed` rises with the 2005 count: 10% at 0, 21% at 8–15, 39% above 30.
- Rated trees are exactly every 5th of the 25,440 other live trees, and all live trees entered as
  18–60 in are rated.
- 29 live trees have an entry of 0 (19) or above 60 (10).

**Inferred**
- Departure 1 (block-face count used as size) is present. Departure 4 is present in nearly all neighbourhoods, with
  a freeze rate of about 0.025 per record. For isolated cases the rate is roughly level
  (0.013–0.022) from the 1st to the 20th record, which supports the constant-rate model. Departure 5 is present.
- Departure 3: no sign, since no gap-free case exists. The rise with the 2005 count is what lost
  sessions produce. Departures 6 and 7: none; the least certain neighbourhood still favours inches by
  12 log-likelihood units. Departure 8: absent.
- Departure 2: no sign. Rank z-scores of the assigned blocks' 2005 counts have mean 0.16, SD 1.04 and minimum
  -2.1 over 108 neighbourhoods, as a random draw would give.

| quantity | estimate | 95% interval |
| --- | --- | --- |
| live_trees | 470,296 | 458,743 – 482,140 |
| dead_and_stumps | 23,062 | 21,400 – 24,854 |
| mean_dbh_in | 10.98 | 10.70 – 11.27 |
| large_trees | 40,909 | 36,743 – 45,548 |
| poor_condition_pct | 4.70 | 4.15 – 5.32 |
| planetree_live | 59,478 | 50,134 – 70,565 |
| manhattan_live | 57,805 | 55,573 – 60,127 |
| oak_pct | 12.21 | 11.31 – 13.18 |

The wide `planetree_live` interval is probably due largely to one block face (410251, SI01) with 56 planetrees.

**Not settled by the files**
- What stood on lost block faces beyond the gap, and how a gap shared by adjacent ones divides.
- Whether the 36 trailing cases were lost or passed over.
- A weak preference for block faces with few trees inside a single neighbourhood.
- Whether crews missed or misidentified trees, or mistyped individual diameters below 60 in.

## 6. Limitations

- Balancing assumes that, given the 2005 count, drawn and visited blocks resemble the others. If
  *all* high-count blocks of a neighbourhood are passed over, their level comes from the borough
  curve. With heavy passing over, simulated errors were largest and coverage was lower.
- A freeze rate that changes within a session would bias the size of lost blocks.
- With heavy losses `planetree_live` was 1–2% low in simulation (weights are capped, trees are clustered).
- Unit detection assumes a whole neighbourhood shares one unit and that the rating rule was followed.
- Systematic selection is treated as a random-order draw in the variance.
- The simulated population reuses season A's blocks, so its realism beyond that season is untested.
