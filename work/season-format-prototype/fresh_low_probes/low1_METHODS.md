# Street-tree sample inventory: what `estimate.py` does

`python3 estimate.py <season dir> <output csv>` writes the eight estimates and
prints the diagnostics quoted below (names in `code` are printed names).

## 1. Checks against the protocol and corrections

| departure | how it is recognised | what is done |
| --- | --- | --- |
| 1. wrong size in stage 1 | The take-all rule and the systematic selection are replayed in every borough with both sizes (sum of `trees_2005`, number of block faces). For each, the set of random starts that would give exactly the observed neighbourhoods is computed; it is empty if the size was not the one used. | Inclusion probabilities come from the size that reproduces the selection. One script is assumed for all boroughs. |
| 2. block faces with few 2005 trees favoured | Mean rank of the 2005 counts of the assigned blocks against the frame, by neighbourhood (`stage2_favoured_small`, z < -3). Diagnostic only. | No yes/no decision: every neighbourhood is estimated conditionally on the 2005 count (section 2), which is valid with or without the departure. |
| 3. assigned block passed over | Running numbers of the handheld. A missing block with no gap in the numbers between its completed neighbours never had a session. | Treated as not sampled; the same conditioning on the 2005 count applies. |
| 4. session lost | A gap of k numbers: a session with at least k records was lost. | The block has at least k records; its expected number is estimated (section 2). |
| 5. double upload | Same `block_id` and `tree_id` twice. | One copy kept. |
| 6, 7. circumference or centimetres | Likelihood of each unit by neighbourhood, from (a) ratings: with the right unit, every live tree of 18-60 in is rated and the others at the sampling rate; (b) which integers occur, since converted whole inches reach only some integers; (c) weakly, the mean log diameter. | All entries of the neighbourhood divided by pi or 2.54 and rounded; an entry of 0 stays 0. |
| 8. rating interval | Most common spacing of rated trees in the ordered list (`rating_step`). | Weight = other live trees / rated other live trees, so the interval need not be assumed. |

Set aside: live trees with (converted) diameter 0 or above 60 in count as live,
but not in `mean_dbh_in` or `large_trees`. Dead trees and stumps enter only
`dead_and_stumps`.

When several blocks in a row are missing, the gap is only their total. The
program computes, for each block, the probability of each possible number of used
records (0 = passed over) given that total. Missing blocks after the last
completed session have no gap to read and get model probabilities.

## 2. From sample to estimates

1. **Freeze rate.** A constant chance of freezing per record is estimated by
   neighbourhood, shrunk to the season's rate. Long sessions are lost more often,
   so a completed block with N records gets weight (1 - rate)^-N.
2. **Lost blocks.** Expected records = weighted mean over completed blocks with at
   least k records and a similar 2005 count, mainly from the same neighbourhood.
   Composition is that of the weighted completed blocks.
3. **Neighbourhood totals.** For each variable a curve over the 2005 count is
   fitted using comparisons inside neighbourhoods only (Poisson likelihood, one
   free level per neighbourhood, penalised). The total is the neighbourhood's
   level times the sum of the curve over *all* its block faces in the frame.
4. **Borough totals.** Take-all neighbourhoods count as themselves. The others
   are weighted by 1/inclusion probability in a ratio to the expected records
   known for all neighbourhoods, plus a small regression on the 2005 total. City
   totals are sums over boroughs.

Denominators: `mean_dbh_in` = estimated diameter sum / estimated number of live
trees with diameter 1-60 in; `poor_condition_pct` and `oak_pct` = estimated Poor
or oak trees / estimated number of **all** live trees. Trees without a rating are
represented by the rating weights, not imputed.

## 3. Intervals

The variance (linearised for ratios) adds: between-neighbourhood variance with a
finite-population factor, by borough; block-level variance inside neighbourhoods,
using completed blocks only; variation of neighbourhoods around the common curve;
and uncertainty of the curve (12 delete-a-group replicates, each limited to 4
times the median deviation). Intervals are estimate +/- t x standard error, with
Satterthwaite degrees of freedom and the lower end cut at 0. Standard errors are
multiplied by 1.07, a factor chosen from the simulations below.

**Simulation check.** Synthetic populations were built by copying season_a blocks
over the frame, and seasons drawn with random mixtures of all eight departures.
On 300 fresh seasons (after the 1.07 was fixed, before the replicate limit was
added):

| quantity | mean rel. error | RMS rel. error | coverage | rel. half-width |
| --- | --- | --- | --- | --- |
| live_trees | 0.2% | 2.5% | 96% | 4.4% |
| dead_and_stumps | 0.2% | 4.6% | 94% | 10.0% |
| mean_dbh_in | 0.1% | 1.8% | 95% | 3.5% |
| large_trees | 0.2% | 7.5% | 95% | 12.8% |
| poor_condition_pct | 0.1% | 6.9% | 94% | 13.2% |
| planetree_live | 1.1% | 9.8% | 96% | 24.2% |
| manhattan_live | -0.1% | 5.0% | 98% | 7.0% |
| oak_pct | -0.2% | 4.4% | 96% | 10.0% |

In all 300 the unit of every neighbourhood, the stage-1 size and the rating
interval were identified correctly.
With the replicate limit in place, the first 180 of the same seasons were re-run: coverage was
94% to 98% by quantity, and the half-width of `planetree_live` went from 22.5% to 19.7%.

## 4. Season_a

**Observed**
- 34,631 records, 1,802 of them exact repeats, making up 333 whole block faces
  (`duplicate_records`, `duplicate_sessions`); 32,829 remain, 31,243 live.
- 6,480 assigned blocks in 108 neighbourhoods, 60 in each; 933 `not_completed`.
- All live trees with an entry of 18-60 in are rated (`must_rated_share` 1.0).
  Among the other 25,440, rated trees are exactly 5 apart throughout
  (`rating_step_share` 1.0).
- 29 live trees have an unusable diameter: 19 zeros and 10 above 60 in.
- Every single missing block between completed ones has a gap of at least 1 number.

**Inferred**
- Departure 1 is present: block counts reproduce the selection in 5 of 5
  boroughs, 2005 tree counts in none (`stage1_boroughs_reproduced`); in Staten
  Island a neighbourhood certain under the protocol was not selected.
- Departure 5 is present (repeats above).
- Departure 4 is present and widespread: about 928 lost sessions, 2 to 16 in every
  sampled neighbourhood, about 2.5% per record (`freeze_rate_per_record`).
- No sign of departure 3: no gap of zero was found. The 5 blocks in `passed_over`
  are leftover model probability, not detections.
- No sign of 2 (no neighbourhood with z < -3; mean z 0.16, sd 1.04), of 6 or 7
  (`units` empty), or of 8 (interval 5).

Estimates (95% interval):

| quantity | estimate | 95% interval |
| --- | --- | --- |
| live_trees | 471,047 | 457,443 to 484,651 |
| dead_and_stumps | 22,833 | 21,174 to 24,492 |
| mean_dbh_in | 10.99 | 10.70 to 11.29 |
| large_trees | 40,567 | 36,176 to 44,957 |
| poor_condition_pct | 4.73 | 4.17 to 5.30 |
| planetree_live | 61,322 | 51,227 to 71,418 |
| manhattan_live | 58,250 | 55,457 to 61,044 |
| oak_pct | 12.11 | 11.18 to 13.03 |

**Not settled by the files**
- What was on the lost blocks beyond the minimum given by the gap.
- Which of several consecutive missing blocks used which numbers, and whether
  missing blocks after the last completed session were lost or passed over.
- A mild preference for small blocks in one office cannot be told from chance.
- Whether the crews' plausible-looking diameters and species are right.

## 5. Limitations

- Conditioning on the 2005 count corrects departures 2 and 3 only if selection
  depended on nothing else related to the trees. Where an office avoided large
  blocks almost entirely, the estimate leans on the curve of other neighbourhoods.
- The freeze rate is assumed constant within a session. In season_a it looked
  roughly flat (about 2% for the first 5 records, 1.3-1.8% for records 6 to 16).
- Unit detection assumes one unit per neighbourhood for the whole season.
- The simulated populations are copies of season_a blocks, and the strength of
  the simulated departures was my choice. The coverages above are evidence under
  those assumptions, not a guarantee; intervals were wider than needed for
  `planetree_live` when offices strongly favoured small blocks.
- The inflation factor and penalties were tuned on simulations of the same kind.
