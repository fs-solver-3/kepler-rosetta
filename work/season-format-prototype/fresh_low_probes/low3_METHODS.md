# Methods: street-tree sample inventory

`estimate.py` reads one season, checks it against the protocol, undoes what can be undone, and writes eight estimates
with 95% intervals. It is deterministic and holds no season-specific constants; it does carry fixed tuning constants
(kernel widths, donor weights, priors for the unit test) chosen by judgement and simulation.

## 1. Checks and how each departure is decided

| departure | evidence used | action |
| --- | --- | --- |
| 1 wrong size in stage 1 | For each borough and each size measure (sum of `trees_2005`; number of block faces) the certainty rule is applied and the exact share of random starts that gives the observed neighbourhoods is computed. Zero means that the measure cannot have produced the selection. The measure possible in more boroughs is used; ties go to the larger product of shares. | inclusion probabilities use that measure |
| 2 block faces favoured by low 2005 count | not tested; the correction is always on | regression on `trees_2005` within neighbourhood (section 3) |
| 3 block faces passed over | A lost session has used at least one running number, so a run of `not_completed` block faces with fewer missing numbers than block faces contains passed-over ones. In a neighbourhood with such a run (or, where only the end of the list is missing, more than 3 trailing ones) each missing block face gets a probability of being lost rather than passed over, from the gap and the 2005 counts. Elsewhere all are taken as lost. | passed-over ones are treated as not sampled, and handled by the regression on `trees_2005` |
| 4 lost sessions | gap in the running numbers before the next completed block face | contents imputed (section 3) |
| 5 double upload | same `block_id` and `tree_id` more than once | one copy kept (a rated copy if they differ) |
| 6, 7 circumference / centimetres | Per neighbourhood a likelihood for inches, circumference, centimetres: (a) all trees truly 18-60 in must be rated, the others only about one in five; (b) typical size; (c) which whole numbers can occur after conversion; prior in favour of inches | entries divided by pi or 2.54 and rounded to whole inches |
| 8 rating step | number of other live trees / number rated, after the corrections above. The spacing of rated trees in the list is printed as a check. | that ratio is the rating weight |

Set aside: live trees with corrected diameter 0 or above 60 in count as live but are left out of `mean_dbh_in` and
`large_trees`. Rows on block faces that are not completed sample block faces are dropped. Unidentified species stay in
all counts and in the denominator of `oak_pct`, as neither oak nor planetree.

## 2. Denominators

* `mean_dbh_in`: estimated number of live trees with diameter 1-60 in.
* `poor_condition_pct`: estimated number of all live trees, including those with an unusable diameter. Trees of 18-60 in
  have weight 1 (or total/rated if some are unrated); other rated trees have the rating step as weight.
  Unrated trees are represented by the rated ones and are not predicted individually.
* `oak_pct`: estimated number of all live trees.

## 3. From sample to population

1. **Lost sessions.** A freeze can happen at every record, so long sessions are lost more often. The hazard h per record is
   lost sessions / records opened, by neighbourhood, shrunk to the overall value. A session lost after m records had at
   least m trees. Its expected number is the weighted mean of completed block faces with N >= m, with weight (1-h)^-N,
   higher for similar 2005 counts, the same neighbourhood and the same borough. If m is unknown (end of the list) the
   weight includes the chance of loss. A gap shared by several lost sessions is split equally. Status, species,
   diameter and condition follow the neighbourhood's composition, weighted towards the long sessions that get lost
   and shrunk to the borough.
2. **Within neighbourhoods.** Block contents are regressed on the 2005 count (borough intercepts and slopes, a term for
   zero, a bend at 20). The fit is applied to *every* frame block face. The neighbourhood residual mean is added, with
   a neighbourhood slope shrunk according to the evidence for slope differences. If selection or passing over depends only on
   `trees_2005`, this removes its effect up to the fit of the regression.
3. **Between neighbourhoods.** Residual totals of sampled neighbourhoods count once; the residual of unsampled ones is
   predicted per block face from the sampled ones with odds weights (1-pi)/pi. Certainty neighbourhoods represent
   only themselves. Boroughs are added up.

## 4. Intervals

Estimate +/- t x standard error (Satterthwaite degrees of freedom), ratios linearised, cut at 0. The variance adds: spread of
residuals between sampled neighbourhoods (none for certainty ones); block faces within neighbourhoods with
finite-population correction; error of the working regression, clustered by neighbourhood; dependence of the imputed
contents on the completed block faces; and the part of the rating subsample not already in the block-face spread.

### Simulation check

No true values are available, so I built an artificial population on the real frame by resampling season_a block faces, and
simulated seasons with random mixtures of all departures, following the protocol's stages. 800 mixed seasons:

| quantity | mean rel. error | RMS rel. error | coverage | mean rel. half-width |
| --- | --- | --- | --- | --- |
| live_trees | -0.0003 | 0.014 | 0.949 | 0.029 |
| dead_and_stumps | -0.003 | 0.043 | 0.940 | 0.081 |
| mean_dbh_in | +0.001 | 0.012 | 0.950 | 0.024 |
| large_trees | -0.008 | 0.050 | 0.946 | 0.100 |
| poor_condition_pct | -0.005 | 0.074 | 0.950 | 0.140 |
| planetree_live | -0.011 | 0.058 | 0.934 | 0.125 |
| manhattan_live | -0.005 | 0.026 | 0.960 | 0.055 |
| oak_pct | -0.004 | 0.039 | 0.961 | 0.081 |

The stage-1 size and the rating step were right in all 800. In a separate test, in which the unit of each neighbourhood was drawn
at random, it was right in all 2,700 neighbourhoods. The population and the exact form of departures 2 and 3 are my
inventions, and the method was tuned on the same simulator, so these figures are somewhat optimistic.

## 5. Season_a

**Observed**

* 6,480 assigned block faces in 108 neighbourhoods, 60 in each; 5,547 completed, 933 not. No duplicate block faces, and borough and
  neighbourhood agree with the frame. Every completed block face has at least one record.
* Stage 1: with size = `trees_2005` no random start gives the observed neighbourhoods in any borough (in Staten Island
  a certainty neighbourhood is missing). With size = number of block faces every borough is possible (3.7% to 12.7% of the
  starts).
* 1,802 of 34,631 rows are exact repeats, on 333 block faces.
* Every run of missing block faces followed by a completed one has a gap in the running numbers at least as long as the
  run. There are no gaps without a missing block face. 24 neighbourhoods end in missing block faces, which leave no gap.
* The share not completed rises from 10% at 2005 count 0 to about 40% above 25.
* All 5,803 live trees of 18-60 in are rated; the other rated trees are exactly every fifth of the list (all 5,087
  spacings are 5).
* 22 entries are 0 and 16 are above 60 in (raw rows).
* Mean 2005 count of assigned block faces against their neighbourhood: z between -2.2 and 2.5 over 108 neighbourhoods.

**Inferred**

* Departure 1 occurred: number of block faces was used as size.
* Departure 5 occurred (6% of completed block faces).
* Departure 4 occurred throughout, at about 0.025 per record opened. The rate changes little with position in the session, and
  differs little between neighbourhoods (chi-square 136 on 107 df). The rise with the 2005 count is what this mechanism gives.
* No sign of departure 3 (no gap is too short), 2 (z values as expected by chance), 6 or 7 (inches preferred in every
  neighbourhood by at least 16 log-likelihood units), or 8 (step 5).

**Estimates**

| quantity | estimate | 95% interval |
| --- | --- | --- |
| live_trees | 470,541 | 458,079 to 483,003 |
| dead_and_stumps | 22,917 | 21,190 to 24,643 |
| mean_dbh_in | 10.98 | 10.71 to 11.26 |
| large_trees | 40,697 | 36,435 to 44,958 |
| poor_condition_pct | 4.72 | 4.13 to 5.31 |
| planetree_live | 60,510 | 53,534 to 67,487 |
| manhattan_live | 58,037 | 55,340 to 60,734 |
| oak_pct | 12.20 | 11.25 to 13.14 |

**What the files cannot settle**

* Whether missing block faces at the end of a neighbourhood's list were lost or passed over, or which member of a longer run was
  passed over; and what lost sessions contained beyond the number of records.
* Whether a mild preference for low-count block faces existed in a few neighbourhoods.
* Whether single entries, species names or ratings are wrong, and whether 0 or >60 in entries hide large trees.

## 6. Limitations

* If selection or passing over depended on something other than `trees_2005`, the bias remains. If all block faces with high counts
  are missing in a season, their contents are extrapolated.
* With many lost sessions, planetrees are the weak point: in simulated seasons with heavy loss the estimate was
  2% low and coverage 87%. With low-count selection in most neighbourhoods `large_trees` was about 2% low and
  `manhattan_live` 1% low, and the `planetree_live` interval was wider than necessary.
* Unit detection needs some trees of 18 in or more; a neighbourhood with very few could be misjudged.
* Systematic selection has no unbiased variance estimator; it is treated as unequal-probability sampling without
  regard to list order.
