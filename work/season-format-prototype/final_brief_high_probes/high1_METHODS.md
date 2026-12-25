# Estimating the street-tree population from one season's files

`estimate.py` reads the three files of one season and writes eight estimates
with 95% intervals. It has no settings, uses no random numbers and uses no data
other than that season's files. A few constants (relative size of
neighbourhood effects, shape of the block-face variance, smoothing widths,
ridge penalties) were chosen while developing on `season_a`. They affect
efficiency, not what is being estimated.

In this document **observed** means read directly from the files, **inferred**
means it follows from the files plus the protocol's rules or a model, and
**not settled** means the files cannot decide it. "The simulations" are
described in section 6; they use synthetic populations, not the real one.

## 1. Checking a season and deciding which departures are present

The numbers are those of the protocol's list.

| departure | check | decision |
| --- | --- | --- |
| 1 size used in stage 1 | For each candidate size (sum of `trees_2005`; number of block faces) the certainty rule is applied and every possible random start of the systematic draw is tried, borough by borough. | The size with the fewest selections that cannot be reproduced is used in all boroughs (one script); ties go to the higher probability of the starts that fit. The inclusion probabilities follow from it. |
| 2 field office favoured small block faces | Rank test per neighbourhood of the assigned faces' 2005 counts against all its faces. | Reported only. The estimator adjusts for the 2005 count in every neighbourhood, so it needs no yes/no decision. |
| 3 block faces passed over, 4 sessions lost | Running numbers, see below. | Each `not_completed` face gets a probability of being a lost session. |
| 5 session uploaded twice | Same `block_id` and `tree_id` more than once. | Extra copies are dropped. |
| 6, 7 circumference or centimetres | Every live tree of 18-60 in true diameter is rated, others only every k-th. Under each of the three readings the program scores whether trees that would be 18-60 in are all rated and the rest sparsely. | Best reading per neighbourhood; inches unless another is clearly better. Circumference and centimetres can tie here. The tie is broken by the pattern of the entries (whole inches times pi, or times 2.54, rounded, skip most integers) and then, weakly, by typical tree size. |
| 8 rating interval | Other live trees are listed by `block_id`, `tree_id`; the spacing of the rated ones is read off. | Weight = listed / rated. If under 98% of the spacings equal the commonest one, the ratio is taken per neighbourhood. |

**Lost or passed over.** Running numbers are consecutive within a handheld. A
lost session has used at least one number, a face that was passed over none.
Between two completed faces the missing numbers are counted:

* no number missing: every `not_completed` face in between was passed over;
* one face, numbers missing: a lost session, and the count is the number of
  records opened before the freeze;
* several faces, numbers missing: all ways of dividing the missing numbers
  over the faces are weighed by their probability;
* after the last completed face the count is unknown and is averaged over.

Passing over is considered only in a neighbourhood with at least one certain
case. Its probability there is a logistic function of the 2005 count, fitted
on the season.

## 2. Records corrected or set aside

* Second copies of an uploaded session: removed before anything else.
* Diameters of a neighbourhood read as circumference or centimetres: divided
  by pi or 2.54 and rounded to whole inches. The 0 and 60 in limits are
  applied after conversion.
* Live trees with diameter 0 or above 60 in: kept as live trees, for species
  and for condition; left out of `mean_dbh_in` and `large_trees`. In the
  condition list they count among the "other" live trees.
* Blank species: never counted as plane or oak, and the tree stays in the
  denominators.
* Nothing else is edited or removed. No outliers are trimmed.

## 3. Block faces without an inventory and trees without a rating

**Passed over.** Choice depends on the 2005 count, which is known. These faces
are treated as not sampled; the adjustment for the 2005 count (section 4)
represents them.

**Lost sessions are not a random subset.** A handheld can freeze at every
record, so long block faces are lost more often. Leaving them out, or adjusting
only for the 2005 count, biases totals downward.

1. The freeze rate per record is lost sessions / records opened, by
   neighbourhood, shrunk towards the season's rate (gamma-Poisson).
2. The distribution of the number of records on a face is estimated from
   completed faces with weight 1 / (probability that a session of that length
   survives), from faces with a similar expected count, mainly in the same
   borough.
3. A session lost at record k had at least k records. Its number of records is
   the mean of that distribution given "at least k".
4. Given its length, being lost says nothing about what stood on the face. The
   split into live, dead, plane, oak, large and so on comes from per-record
   shares that depend on length, 2005 count and neighbourhood, fitted on
   completed faces.

**Trees without a rating.** A rated tree of 18-60 in has weight 1, another
rated tree the weight in row 8 of the table (about 5, 6 or 8).

## 4. From sample to population

1. *Within a neighbourhood* visited faces (completed and lost) are expanded to
   all faces of the neighbourhood with a level and a shrunken slope on a
   function of the 2005 count. Without a slope this is N/n.
2. *Between neighbourhoods* each is divided by its stage 1 inclusion
   probability, computed from the size the script really used.
3. *Calibration* (generalised regression estimator) to known totals of the
   frame: exactly to the number of faces in each borough, to the faces with a
   2005 count of 0 and to the 2005 trees; with a ridge penalty to hinges of the
   2005 count at 4, 12 and 30, borough versions of these terms, and
   neighbourhood density.

The result is one weight per visited face, used for every quantity.

| quantity | numerator | denominator |
| --- | --- | --- |
| `live_trees`, `dead_and_stumps`, `large_trees`, `planetree_live` | weighted count | none |
| `manhattan_live` | weighted count, weights calibrated to Manhattan | none |
| `mean_dbh_in` | weighted sum of diameters | live trees with diameter 1-60 in |
| `poor_condition_pct` | weighted `Poor` trees, times rating weight | all live trees |
| `oak_pct` | live trees whose species starts with `Quercus` | all live trees, including blank species |

## 5. Intervals

Ratios are linearised. The variance is the larger of two estimates:

* model form: variance components for neighbourhood level and slope and for
  block faces, estimated from the season by borough (boroughs shrunk to the
  city), applied to the actual weights;
* design form: neighbourhood totals of weighted residuals with the factor
  1 - inclusion probability, plus the variance within neighbourhoods.

Both include terms for the unknown length and composition of lost sessions.
`poor_condition_pct` has an extra term for rating only every k-th tree.
Intervals are symmetric on the log scale with t quantiles (60 degrees of
freedom, 25 for Manhattan).

If the analysis raises an error the program writes crude ratio estimates with
+-15% limits, so that a file exists. This did not happen on `season_a` or in
any reported simulation run.

## 6. How it was tested

Synthetic populations were built on the real frame from `season_a`: each
neighbourhood borrows block faces, matched on 2005 count, from itself if
sampled or from a similar sampled one of its borough. Seasons with known truth
were drawn under ten settings, 144 seasons each (24 populations x 6): no
departures, departure 1 alone, a copy of `season_a`, losses, 2 alone, 3 alone,
and four mixtures up to every neighbourhood affected by 2, 3 and 4.

| quantity | coverage, all 1,440 | mean error, all | RMSE, no departures | RMSE, like `season_a` | half-width, like `season_a` |
| --- | --- | --- | --- | --- | --- |
| live_trees | 96% | -0.2% | 1.3% | 1.3% | 2.6% |
| dead_and_stumps | 95% | -0.4% | 4.3% | 4.0% | 8.6% |
| mean_dbh_in | 95% | +0.2% | 1.2% | 1.4% | 2.5% |
| large_trees | 94% | -0.0% | 4.6% | 6.1% | 10.4% |
| poor_condition_pct | 97% | +0.1% | 5.3% | 6.3% | 13.3% |
| planetree_live | 94% | -0.6% | 5.0% | 6.3% | 9.9% |
| manhattan_live | 98% | +0.2% | 2.3% | 2.3% | 5.2% |
| oak_pct | 96% | -0.1% | 3.6% | 4.1% | 8.3% |

The averages hide variation: coverage by setting ranged from 84%
(`planetree_live`, like `season_a`, with a mean error of -2.1%) to 100%. In the
worst mixture the RMSE of `planetree_live` was 15%. The Manhattan t quantile
was lowered after this run (from 14 to 25 degrees of freedom, about 4%
narrower), because its intervals were too wide. In all 1,440 runs the stage 1
size, the rating interval and every neighbourhood's unit were identified
correctly, and the estimated number of lost sessions was within 20 of the truth
(out of up to 832). The unit result is helped by the simulator rounding whole
inches times the factor; with fractional diameters instead, 2 neighbourhoods in
36 seasons were read as centimetres when they were circumference.

These results show that the program works if the real fieldwork resembles the
simulator. They are not a check against the real population.

## 7. What was found in `season_a`

**Observed**

* 74,981 frame faces; 108 neighbourhoods, 60 assigned faces in each (6,480);
  5,547 completed, 933 `not_completed`. Every completed face has at least one
  record.
* 34,631 rows, of which 1,802 are second copies: 333 faces have every record
  exactly twice, none a part. 32,829 records remain: 31,243 live, 1,586 dead or
  stumps. **Departure 5 is present.**
* Stage 1: with the number of block faces as size a random start reproduces the
  selection exactly in all five boroughs. With the 2005 sum none does; at least
  19 of the 108 selections cannot be matched, one of them a certainty
  neighbourhood in Staten Island. **Departure 1 is present.**
* Every one of the runs of `not_completed` faces that is followed by a
  completed face with records has numbers missing, and no number is missing
  anywhere else.
* `not_completed` is commoner where the 2005 count is high: 10% for 0-4 trees,
  17% for 5-12, 24% for 13-24, 41% above 24.
* All 5,803 live trees entered as 18-60 in are rated. Of the other 25,440
  exactly every fifth is (5,088, all spacings equal 5). **Departure 8 is
  absent**, and so is any sign of departures 6 and 7: inches is the best reading
  in all 108 neighbourhoods.
* 19 live trees have diameter 0 and 10 have more than 60 in. All 1,586 blank
  species are dead trees or stumps; no live tree has a blank species.

**Inferred**

* All 933 `not_completed` faces are lost sessions (**departure 4 is present, in
  every neighbourhood**) and none was passed over (no sign of departure 3).
  Their higher frequency at high 2005 counts is what a constant freeze rate per
  record produces: longer faces are lost more often.
* The freeze rate is about 0.025 per record opened. Boroughs range from 0.022
  to 0.026, and neighbourhood variation is only slightly more than chance
  (chi-square 134 on 107 degrees of freedom).
* No sign of departure 2: the rank z-scores of the 108 draws have mean 0.16 and
  standard deviation 1.04, as for random draws, and none is below -3.

**Estimates**

| quantity | estimate | 95% interval |
| --- | --- | --- |
| live_trees | 471,051 | 460,382 - 481,968 |
| dead_and_stumps | 22,777 | 21,039 - 24,658 |
| mean_dbh_in | 10.99 | 10.73 - 11.26 |
| large_trees | 40,270 | 36,274 - 44,706 |
| poor_condition_pct | 4.68 | 4.11 - 5.33 |
| planetree_live | 59,875 | 54,029 - 66,355 |
| manhattan_live | 58,438 | 55,855 - 61,140 |
| oak_pct | 12.23 | 11.31 - 13.22 |

**Not settled by the files**

* For the 24 runs at the end of a neighbourhood's list the running numbers
  cannot tell a lost session from a face passed over. They are taken as lost
  because no certain case of passing over exists.
* A mild preference for small faces in a few neighbourhoods would not be
  visible in 60 draws. The estimates adjust for the 2005 count anyway.
* What stood on the lost faces beyond the number of records opened.
* Whether crews or arborists judged status, species and condition correctly.
  A wrong single diameter inside 1-60 in cannot be seen either.

## 8. Limitations

* Lost sessions are assumed to freeze at a constant rate per record within a
  neighbourhood. Very long faces rarely survive, so their number and
  composition rest on few cases. This matters most for `planetree_live`: in
  `season_a` only 5 completed faces have more than 40 records, and 40% of their
  trees are planes.
* Departures 2 and 3 are assumed to depend on the 2005 count only. If a field
  office reacted to something it saw on the street, the bias remains.
* Where nearly all high-count faces were avoided, their trees are extrapolated
  from other neighbourhoods; weights and intervals grow, and estimates can be a
  few percent off (live trees -0.6% on average in the two mixtures with strong
  selection and departure 1).
* A neighbourhood with few trees near the 18 in limit may be read as centimetres
  instead of circumference or the reverse, a 20% error in its diameters.
* Systematic selection has no unbiased variance estimator; the intervals treat
  the draw as if neighbourhoods were in no particular order.
* The simulations reuse the block faces seen in `season_a` and assumed forms and
  strengths of the departures. Coverage on the real population may differ.
