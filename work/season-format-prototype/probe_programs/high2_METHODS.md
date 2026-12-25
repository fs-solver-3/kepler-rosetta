# Methods

`python3 estimate.py SEASON_DIR OUT_CSV` reads the three files of one season, writes the
eight estimates with 95% intervals, and prints its diagnostics on stderr. Nothing is
random, no estimate from one season is stored for use in another, and a run takes a few
seconds. Labels used below: **observed** (read directly from the files), **inferred**
(a conclusion that needs an assumption), **not settled** (the files cannot decide).

## 1. Checks against the protocol, and corrections

| departure | how the program decides | what it does |
|---|---|---|
| 1. Size measure in stage 1 | For each size measure (sum of `trees_2005`; number of block faces) it rebuilds the outright selections and the systematic selection in each borough, and asks whether any random start gives the selected set. The measure with fewer impossible boroughs wins; ties go to the larger length of admissible starts. | Uses the inclusion probabilities of that measure. |
| 2. Block faces favoured by the office | Rank test of the assigned `trees_2005` against all block faces of the neighbourhood (reported if z < -3). | The estimator conditions on `trees_2005` in every neighbourhood, flagged or not, so no decision depends on this test. |
| 3. Block faces passed over | A not-completed block face with no unused running numbers between its completed neighbours had no session. Runs with unused numbers and several block faces are split by probability. | Treated as not sampled, given `trees_2005`. |
| 4. Lost sessions | Unused running numbers where a not-completed block face stands. | The size of the block face is imputed (section 2). |
| 5. Double uploads | Repeated `tree_id`. | First copy kept. |
| 6, 7. Circumference, centimetres | Per neighbourhood, likelihood of the entries under inches, circumference and centimetres. Main evidence: every live tree of 18-60 in must be rated and the others only at the season's rate. Secondary evidence, down-weighted: the distribution of diameters over all neighbourhoods. | Entry divided by pi or 2.54 and rounded to the whole inch, for the whole neighbourhood. |
| 8. Rating interval | Spacing of rated trees in the ordered list of other live trees, after the corrections above. | Weight = listed trees / rated trees, which is right for any interval. |

Records set aside: second copies (all quantities); live trees with corrected diameter 0 or
above 60 in (only from quantities that use diameter; they still count as live trees, and
they belong to the list of "other" live trees for the rating). Nothing else is removed.

## 2. Block faces without an inventory

*Passed over*: their chance of being missed depends on `trees_2005`, which is known, so
they are predicted like block faces that were never assigned.

*Lost sessions*: long sessions are lost more often, so leaving these block faces out
would bias every count downwards. If the handheld freezes with a constant chance per
record, the unused numbers `k` say that the block face has at least `k` records. Its
expected size is the mean of the size distribution above `k`. That distribution comes
from completed block faces with similar `trees_2005`, scaled to the neighbourhood's level
and weighted by (1-p)^(-size), because completed block faces are themselves a selection
towards small ones. The loss rate p is estimated per neighbourhood and shrunk to the season's
rate. Runs with several not-completed block faces share their unused numbers by
enumerating the splits. Where nothing follows the block face, `k` is unknown and the
size is taken from the distribution of sizes given a loss. The other variables of a lost
block face (dead, diameter, species, ...) follow from the imputed size and the
neighbourhood's composition.

## 3. From the sample to the estimates

1. **Common curve.** For each variable a curve on `trees_2005` (zero indicator, square
   root, linear up to 40, and a shrunken borough-specific slope) is fitted within
   neighbourhoods.
2. **Neighbourhood totals.** The curve is summed over all block faces of the sampled
   neighbourhood, and the neighbourhood's own mean deviation is added. The deviation grows with
   the curve to a degree fixed per variable (`THETA`).
3. **Boroughs.** Neighbourhoods taken outright represent themselves. For the rest, a
   difference estimator is used: the prediction summed over all neighbourhoods plus the
   weighted (1/inclusion probability) mean deviation of the sampled ones, scaled to the
   borough's number of block faces. The prediction contains the curve, one slope on
   mean `trees_2005`, and a smoothed value from adjacent sampled neighbourhoods
   (never the neighbourhood's own). Adjacency is inferred from alternating `block_id`s.
   No smoothing is used for dead trees and stumps or for condition.

Denominators:

* `mean_dbh_in`: estimated number of live trees with corrected diameter 1-60 in.
* `poor_condition_pct`: estimated number of all live trees, including those with an
  unusable diameter. Trees of 18-60 in have weight 1, the other rated trees listed/rated.
  Unrated trees are never counted as "not poor".
* `oak_pct`: estimated number of all live trees; a live tree with blank species would
  stay in the denominator and count as not oak (none occurs in season_a).

## 4. Intervals

The variance is computed for the linearised quantity and is the sum of:

* variation between neighbourhoods within boroughs, with the factor 1 - inclusion
  probability (zero for neighbourhoods taken outright);
* variation of block faces within neighbourhoods, with a finite-population factor,
  increased where many sessions were lost, plus the every-k-th rating noise and an
  allowance for neighbourhood-specific slopes when the sample is unbalanced on
  `trees_2005`;
* the error of the common curve, which matters only in unbalanced samples.

The interval is estimate +/- t x standard error, with approximate degrees of freedom, and
is cut at 0 (and at 100 for percentages).

**Check by simulation.** I built eight synthetic populations on the real frame by reusing
season_a's block faces, simulated seasons with known truth, and ran the program 240 times per
scenario. The numbers below are for the delivered version.

| scenario | largest absolute bias of the 8 | coverage, range over the 8 |
|---|---|---|
| no departure, size = blocks | 0.5% | 94-98% |
| no departure, size = trees | 0.4% | 93-98% |
| lost sessions, 2.5% per record, everywhere | 1.1% | 94-98% |
| 60% of offices favouring small block faces | 1.0% | 91-95% |
| 60% of offices passing over block faces | 0.7% | 92-96% |
| random mixture of all departures | 0.7% | 93-97% |

Typical root mean square relative errors in the mixture: live trees 1.2%, dead and stumps
3.8%, mean diameter 1.1%, large trees 4.4%, poor condition 7.3%, planetree 4.4%,
Manhattan 2.7%, oak 3.8%. In 40 mixed seasons all 4,320 neighbourhood units, all 40 size
measures and all 40 rating intervals were identified. The scenarios were also used to
debug and adjust the variance formula (the last adjustment was judged on these seeds), so this is
not an independent test. The simulation code is not part of the delivery.

## 5. What season_a shows

Observed:

* **Double uploads present.** 2,002 of 34,839 records repeat a `tree_id`, always as exact
  copies of the block face's whole session, on 332 block faces, never more than two copies.
  32,837 records remain, of which 31,225 are live trees.
* **Stage 1 did not use `trees_2005`.** With that size the selected set is impossible in
  all 5 boroughs (in Staten Island SI48 should have been taken outright and is absent).
  With the number of block faces it is possible in all 5.
* **No unit error.** All 6,024 live trees with an entry of 18-60 are rated, in all 108
  neighbourhoods. The narrowest log-likelihood margin of the unit decision is 62.
* **Rating interval is 5, as instructed.** The 5,040 rated trees among the 25,201 others
  are exactly 5 positions apart throughout. This also confirms the de-duplication and the units.
* 947 of 6,480 assigned block faces are not completed. Every such run that is followed by
  a completed block face has at least one unused number, and there are no unused numbers
  elsewhere. Every completed block face has at least one record.
* 16 live trees have an unusable diameter (9 with 0, 7 above 60 in).

Inferred:

* **Lost sessions present, throughout the city.** The not-completed share rises from 10%
  where `trees_2005` is 0 to 50% where it is above 30. That alone could mean passing over,
  but the unused numbers show sessions that were opened. The constant-rate model fits: the rate implied
  by the sizes of completed block faces (0.02508) equals the rate counted from the running
  numbers (0.02509), and the rate by position in the session shows no trend. Lost block
  faces average about 10.4 records against 5.9 on completed ones.
* **No sign of passing over or of favoured draws.** No run has zero unused numbers; the
  model assigns 0.4 of 947 block faces to passing over. No neighbourhood has z < -3 in the
  draw test, and the mean z is 0.07.
* Ignoring the losses matters: a plain estimate from completed block faces weighted
  by borough gives about 424,000 live trees, against 468,800 here.

Not settled:

* Not-completed block faces after the last completed one (24 runs) and those in runs of
  several could include a block face passed over.
* Mild favouring in single neighbourhoods cannot be told from chance with 60 block faces.
* Whether the crews' entries, species names or the older census are right.

| quantity | estimate | 95% interval |
|---|---|---|
| live_trees | 468,805 | 457,580 - 480,029 |
| dead_and_stumps | 23,868 | 22,188 - 25,548 |
| mean_dbh_in | 11.00 | 10.76 - 11.24 |
| large_trees | 41,635 | 37,903 - 45,367 |
| poor_condition_pct | 4.60 | 4.02 - 5.18 |
| planetree_live | 56,888 | 52,312 - 61,464 |
| manhattan_live | 63,035 | 59,868 - 66,202 |
| oak_pct | 12.53 | 11.68 - 13.38 |

## 6. Limitations

* Season_a contains only departures 1, 4 and 5. The handling of 2, 3, 6, 7 and of other
  rating intervals was tested only on simulated seasons, whose form of each departure is
  my assumption.
* Favouring and passing over are assumed to depend on `trees_2005` only. An office that
  also reacted to what is on the street would cause a bias that the files cannot show.
* The loss correction assumes the same chance of loss for every record of a neighbourhood.
* When small block faces dominate a sample, large ones are predicted from the common
  curve; coverage was lowest there (91-95%).
* A few constants (`THETA`, `SLOPE_CV`, `SPATIAL`, the ridge) were set from season_a. They
  shape how information is shared, and contain no population totals.
* The synthetic populations resemble season_a by construction, so real errors may be
  somewhat larger than in the table of section 4.
* If the full procedure stops with an error, the program writes a plain weighted estimate
  with a +/-20% interval and says so on stderr. This is a safeguard, not an estimate to rely
  on. It never occurred in the runs above.
