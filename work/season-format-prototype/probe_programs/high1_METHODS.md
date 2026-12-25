# Methods

`estimate.py SEASON_DIR OUT_CSV` turns one season's files into eight population
estimates with 95% intervals. It uses only the season's three files, plus one weak
prior on a curve shape taken from season_a (section 3). `SEASON_REPORT=1` in the
environment prints the diagnostics quoted here to stderr. One run takes a few
seconds.

"Face" means block face, "neighbourhood" means `nta`, x is `trees_2005`.

## 1. Checking the files against the protocol

| departure | how it is decided | what is done |
| --- | --- | --- |
| 1 wrong size in stage 1 | The systematic draw is replayed for every random start, with size = sum of x and with size = number of faces. The share of starts giving exactly the neighbourhoods in the sample is computed per borough; the size with the larger product over boroughs is used. | Take-all set and inclusion probabilities are computed from the size actually used. |
| 2 faces favoured by low x | Mean rank of x among assigned faces, compared with its expectation under simple random sampling (`assignment_z`). Reported only. | No switch: every neighbourhood total is always predicted over all its faces from x, which removes selection that depends on x. |
| 3 faces passed over | A run of `not_completed` faces between two completed ones with **no** missing running numbers: no session was opened. | Expected records given x. |
| 4 session lost | The same kind of run **with** missing running numbers. The number missing is how many records the session had opened, so a lower limit for the face. | Expected records given x and given at least that many. |
| 5 session uploaded twice | A (`block_id`, `tree_id`) pair occurs again. | Second copy dropped. |
| 6, 7 circumference or cm | Each neighbourhood is scored for inch, circumference and cm: (a) all live trees of 18-60 in must be rated and the others only about 1 in 5-8; (b) converted entries must have the season's common diameter distribution, and may fall only on rounded multiples of whole inches. | Every entry of the neighbourhood divided by pi or 2.54 and rounded to a whole inch, before any other diameter rule. |
| 8 rating interval | Most frequent step between rated trees in the ordered list of the other live trees. | Weight of a rated tree outside 18-60 in = listed trees / rated trees, i.e. the interval really used. |

Runs with several missing faces, or at the end of a neighbourhood's list, can mix
departures 3 and 4. All splits of the missing numbers over the faces are then
summed, weighted by their probability, with a passing-over rate estimated from the
unambiguous runs of the season.

## 2. Records corrected or set aside

* Second copies of uploaded sessions: dropped.
* Entries in circumference or centimetres: converted.
* Live trees with diameter 0 or above 60 in (after conversion): kept as live trees,
  and in the oak, plane-tree, Manhattan and condition figures; left out of
  `mean_dbh_in` and `large_trees`.
* Dead trees and stumps: only in `dead_and_stumps`.

## 3. From the sample to the estimates

1. **Curve.** Records expected on a face = (neighbourhood level) x g(x), where g is
   piecewise linear with a separate value at x = 0 and a slope adjustment per
   borough, fitted over the season. A weak pull towards the shape seen in season_a
   matters only when a season has almost no face with a high x.
2. **Faces without an inventory.** The risk of a freeze is taken as constant per
   record, and estimated per neighbourhood (gamma-Poisson, possibly zero). Big faces
   are therefore lost more often even at equal x. Completed faces of n records get
   weight (1-risk)^-n when the distribution of n is formed, and a lost face gets
   E(n | x, n >= numbers used). Curve, levels, risk and expected counts are iterated.
   Live trees, diameters, species etc. of such a face are the expected count times
   the neighbourhood's amount per record, adjusted for n and x.
3. **Neighbourhood total** = (sum over assigned faces) / (sum of g over assigned
   faces) x (sum of g over all faces), per variable, each with its own curve.
4. **Borough total** = totals of the selected neighbourhoods + for the others, their
   2005-based expectation x the observed/expected ratio of the selected ones, with
   weights 1/pi - 1 (pi = stage 1 inclusion probability).

**Denominators.** `mean_dbh_in`: estimated number of live trees of 1-60 in.
`oak_pct`: estimated number of all live trees. `poor_condition_pct`: estimated number
of all live trees, rated or not; the numerator is Poor trees of 18-60 in (all rated)
plus Poor trees among the others times the rating weight. Trees without a rating are
thus represented by the rated ones of their class and never counted as "not poor".

## 4. Intervals

Linearisation, for totals and ratios alike, adding:

* between-neighbourhood variance of the non-certainty neighbourhoods, with finite
  population correction, times 1.25. The factor is a judgement: in the simulation
  below, the exact variance of the systematic draw exceeded the usual approximation
  in some borough/quantity combinations (most for large trees in Staten Island);
* variance between faces, where imputed faces carry only the information they have,
  so the interval widens with the missing faces;
* error of the season-wide curve, and neighbourhood departures from it, which are
  near zero for a random sample and grow when departures 2 or 3 are present.

A t quantile with Satterthwaite degrees of freedom is used, and the interval is
symmetric on the log scale. If the full method fails numerically, a plain weighted
estimate with +-15% limits is written and a message goes to stderr.

## 5. Validation (simulation, not field truth)

Populations were synthesised by copying season_a's completed faces onto all 74,981
frame faces (24 versions), and seasons were drawn from them. 384 fresh seasons each:

| | mix: rel. bias % | RMSE % | coverage | half-width % | as season_a: bias % | RMSE % | coverage | half-width % |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| live_trees | -0.2 | 1.3 | .96 | 2.7 | 0.1 | 1.2 | .96 | 2.4 |
| dead_and_stumps | 0.4 | 4.5 | .95 | 8.7 | -0.1 | 3.6 | .97 | 7.5 |
| mean_dbh_in | 0.1 | 1.3 | .96 | 2.7 | 0.2 | 1.2 | .94 | 2.3 |
| large_trees | 0.3 | 5.3 | .95 | 10.9 | 0.5 | 5.2 | .91 | 9.5 |
| poor_condition_pct | 0.2 | 7.8 | .94 | 14.4 | 0.2 | 5.7 | .96 | 11.2 |
| planetree_live | -0.8 | 5.1 | .95 | 10.2 | -0.1 | 4.4 | .95 | 8.4 |
| manhattan_live | -0.2 | 3.1 | .96 | 6.3 | 0.3 | 2.3 | .98 | 5.5 |
| oak_pct | 0.3 | 4.1 | .96 | 8.4 | 0.9 | 3.6 | .94 | 7.0 |

"Mix" switches the eight departures on and off at random strength; "as season_a" has
departures 1, 4 and 5. In both sets the stage 1 size, the rating interval and the unit
of every neighbourhood were identified correctly in all seasons. The method was
developed on the same synthetic populations (other random seeds), and they inherit
season_a's features, so these figures are likely somewhat optimistic.

## 6. What season_a shows

**Observed**

* Stage 1: with size = sum of x, no random start gives the selected neighbourhoods in
  any of the five boroughs, and in Staten Island a take-all neighbourhood is absent.
  With size = number of faces, every borough has starts that do (shares 0.011 to
  0.159).
* 332 sessions (2,002 records) occur twice, always as complete identical copies.
* 947 of 6,480 assigned faces have no inventory. All 667 single missing faces that
  lie between two completed ones have missing running numbers, as have all longer
  runs between completed faces; no numbers are missing anywhere else.
* The share without inventory rises from 10% at x = 0 to 50% at x above 30.
* Ranks of x of the assigned faces: `assignment_z` has mean 0.07 and standard
  deviation 0.97 over 108 neighbourhoods, 4 beyond +-1.96 (about 5 expected).
* All 6,024 live trees entered as 18-60 in are rated. In the ordered list of the other
  25,201 live trees, rated trees are exactly every fifth one: 5,039 steps of 5 and no
  other step.
* 16 live trees have an entry of 0 or above 60. Every completed face has at least one
  record. Every live tree has a species.

**Inferred**

* The central office used the number of faces as size (departure 1).
* Sessions were lost (4) in all 108 neighbourhoods and some uploaded twice (5).
* No sign of departures 2, 3, 6, 7 or 8. For units, inch beats the next best unit by
  at least 192 log-likelihood points in every neighbourhood.
* The risk of a freeze does not depend on how far the session has got: among the
  single missing faces, 0.019, 0.019, 0.017, 0.018 and 0.019 losses per record at
  records 1-2, 3-4, 5-8, 9-12 and 13-20. With all missing faces the risk is about
  0.025 per record. So the rise of missing faces with x is what departure 4 alone
  produces, and the completed faces under-represent well-treed ones.

**Estimates**

| quantity | estimate | 95% interval |
| --- | --- | --- |
| live_trees | 467,937 | 455,271 - 480,955 |
| dead_and_stumps | 23,739 | 22,160 - 25,430 |
| mean_dbh_in | 11.12 | 10.84 - 11.40 |
| large_trees | 42,466 | 38,590 - 46,731 |
| poor_condition_pct | 4.62 | 4.10 - 5.21 |
| planetree_live | 57,409 | 52,806 - 62,412 |
| manhattan_live | 62,596 | 59,477 - 65,879 |
| oak_pct | 12.42 | 11.56 - 13.33 |

## 7. What the files cannot settle, and limitations

* How many trees stand on a face without an inventory. Beyond the running numbers
  used, this rests on the assumption that the freeze risk is per record and unrelated
  to anything else about the face.
* The 28 season_a faces at the end of a neighbourhood's list (no later number to
  compare with), and which face of a longer run lost how many records. Passing over a
  face inside a longer run cannot be excluded, only judged unlikely.
* If offices chose or skipped faces by something other than x (e.g. what the crew saw
  on the street), the correction does not remove it.
* Misread diameters inside 1-60 in, wrong species or status, and errors of the rating
  team leave no trace in the files.
* The 80 neighbourhoods not selected in season_a enter only through x and their
  borough's ratio. Systematic selection has no unbiased variance estimator.
* When nearly every office strongly favours or skips faces by x, high-x faces are
  hardly observed and the estimates lean on the curve. In such simulated seasons the
  RMSE rose several-fold, plane trees were underestimated by about 4% when all offices
  passed over faces, and coverage for single quantities fell to 0.81-0.90 in some
  settings.
