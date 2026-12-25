# Methods: population estimates from one season of the street-tree sample

`estimate.py SEASON_DIR OUTPUT` reads the three files of a season, tests them
against each point of the protocol, corrects what the tests show, and writes
eight estimates with 95% confidence intervals. It is deterministic and takes
2-5 s. "Neighbourhood" is an `nta`; "block" is a block face.

Statements are labelled **observed** (read directly from the files),
**inferred** (needs an assumption, which is given) or **not settled**.

## 1. Checks, decisions and corrections

| departure | test | correction |
|---|---|---|
| 1 size measure | The stage 1 rule is replayed per borough with size = sum of `trees_2005` and with size = number of blocks. For each, the share of random starts that returns exactly the neighbourhoods in the file is computed. The measure with the larger product over boroughs is used for all boroughs (one script). | Inclusion probabilities come from the measure found: 1 for those taken outright, n x size / total for the others. |
| 2 blocks with few 2005 trees favoured | No yes/no decision is made. | Every neighbourhood mean is adjusted from the `trees_2005` of its sampled blocks to that of all its blocks (section 3). This corrects any selection depending only on `trees_2005` and changes little when the draw was random. |
| 3 block passed over / 4 session lost | Each handheld numbers records consecutively, so the numbers missing between two completed blocks belong to sessions opened there. A not-completed block with no missing number was passed over; one alone in a gap was lost. Several blocks sharing one gap get probabilities from all possible splits of the gap. After a handheld's last completed session a loss leaves no trace, so the probability rests on the rates in that neighbourhood. | Passed over: left out, covered by the `trees_2005` adjustment. Lost: imputed (section 2). |
| 5 double upload | The same `tree_id` occurs again. | One copy is kept. |
| 6, 7 circumference or centimetres | Every live tree of 18-60 in is rated, the others about 1 in 5-8. For each neighbourhood the likelihood of the rated/unrated pattern is compared for inches, circumference and centimetres; whether entries are values a whole inch can convert to is supporting evidence. | Entries are divided by pi or 2.54 and rounded to whole inches, for all records of the neighbourhood. |
| 8 rating interval | Most frequent spacing of rated trees in the list of other live trees (after steps 5-7, in `block_id`, `tree_id` order). | Weight = listed trees / rated trees in that list. |

**Records set aside.** Second copies of a record are deleted. Live trees with
diameter 0 or above 60 in (after conversion) stay in all counts of live trees,
but not in `mean_dbh_in` or `large_trees`. They belong to the "other" rating
list, as the protocol implies. Nothing else is removed; blank species are kept
and count as neither plane nor oak.

## 2. Block faces without an inventory and trees without a rating

**Lost sessions are not a random subset.** A freeze can strike at each record,
so blocks with many trees are lost more often. With chance p per record, a
block with n trees is completed with probability (1-p)^n. p is (lost sessions)
/ (running numbers used), per neighbourhood, shrunk towards the overall value.

The missing numbers also show how many records, g, a lost session had opened,
so the block has at least g trees. Each lost block gets the weighted mean of
completed blocks that have at least g records and similar `trees_2005`, with
weight 1/(1-p)^n. Blocks of the same neighbourhood have weight 1, others of
the same borough 0.05.

**Passed-over blocks** are assumed to be like other blocks of the same
neighbourhood with the same `trees_2005`.

**Unrated trees.** Live trees of 18-60 in are all rated and count as they are.
Each other live tree gets a predicted chance of `Poor` (by diameter class and
borough, from the rated ones); each rated one adds its weighted difference from
the prediction. This is a difference estimator, so errors in the prediction do
not bias it.

## 3. From the sample to the population

1. *Curve on 2005 counts.* For each variable, block totals are regressed on
   `trees_2005` within neighbourhoods (slope up to 30, bends at 4 and 12, slope
   above 30, step at 0, slope deviation per borough). A mild ridge penalty
   keeps the curve stable if few blocks with high counts were visited.
2. *Neighbourhood mean.* Curve averaged over all blocks of the neighbourhood,
   plus the mean residual of its sampled blocks. The slope may differ between
   neighbourhoods (a shrunken random slope that may rise with the level).
3. *Neighbourhoods not selected.* Curve over their own blocks plus a borough
   regression of the residual means on mean `trees_2005`. Weights are
   blocks x (1/pi - 1 + 0.4): the part 1/pi - 1 protects against selection
   effects, the 0.4 also uses neighbourhoods selected with near certainty.
4. *Total* = selected plus not selected neighbourhoods, summed over boroughs.

**Denominators** (all estimated population totals, not sample counts):

- `mean_dbh_in`: live trees with a diameter of 1-60 in;
- `poor_condition_pct`: all live trees, rated or not;
- `oak_pct`: all live trees, including those with blank species and those with
  a diameter of 0 or above 60.

Ratios are solved so that the estimated total of (numerator - ratio x
denominator) is zero.

## 4. Intervals

Estimate +/- t x standard error, with Satterthwaite degrees of freedom. The
variance has three parts:

- *blocks within neighbourhoods*, with finite population correction, where a
  completed block that stands in for lost ones carries their weight too;
- *between neighbourhoods*, from the borough regression residuals;
- *the curve*, clustered by neighbourhood. It is small for a random draw and
  large if many offices favoured or avoided certain blocks.

Two things are not derived from the season's own files:

- **Planning variances.** Variance components from one season are unstable,
  above all when one unusual neighbourhood is or is not selected. They are
  averaged with equal weight with those of `season_a` (table `PLANNING`), as
  the population is the same every season. This affects widths only; **no
  estimate uses `season_a` data**.
- **Calibration.** In simulation the formula was somewhat too small. The block
  variance is multiplied by 1 + 3 x (share of lost blocks), and standard errors
  by 1.02 to 1.08 (1.15 for `planetree_live`).

### Simulation used to choose and check the method

Eight artificial populations were built on the real frame from the cleaned
`season_a` records; blocks without data were filled from blocks with similar
`trees_2005`. Seasons were drawn from them following the protocol with chosen
departures, and the planning variances were taken from another simulated season
of the same population. Results for the final settings:

| scenario | seasons | bias, live | RMSE, live | coverage over the 8 quantities |
|---|---|---|---|---|
| as `season_a` (1, 4, 5) | 240 | -0.4% | 1.3% | 90-97% (lowest: `planetree_live`; others 94-97%) |
| random mixture of all eight | 400 | -0.2% | 1.8% | 94-95% |
| every office favours low counts (2) | 200 | 0.0% | 1.5% | 94-100% |
| every office passes over high counts (3) | 160 | +0.3% | 1.8% | 94-98% |

RMSE in the mixture: `dead_and_stumps` 4.8%, `mean_dbh_in` 1.3%, `large_trees`
5.8%, `poor_condition_pct` 8.5%, `planetree_live` 7.1%, `manhattan_live` 3.3%,
`oak_pct` 4.8%. The size measure and the rating interval were identified
correctly in all 1,000 seasons. The same simulations were used to set the
tuning values, so these figures are somewhat optimistic.

## 5. Findings in `season_a`

**Observed**

- 6,480 assigned blocks in 108 neighbourhoods (16/20/28/32/12), 60 in each;
  5,547 completed, 933 not. All completed blocks have at least one record.
- *Double uploads:* 1,802 rows repeat an earlier `tree_id`, all identical to
  it, always a whole block: 333 blocks in 106 neighbourhoods. 32,829 records
  remain, 31,243 of them live.
- *Rating:* after removing copies, all 5,803 live trees of 18-60 in are rated.
  In the list of the other 25,440, every spacing between rated trees is exactly
  5 (5,088 rated). The interval is five.
- *Diameters:* in each neighbourhood all entries of 18-60 are rated and about
  20% of the smaller ones, so entries are in inches everywhere. 19 live trees
  have diameter 0 and 10 are above 60 in.
- *Running numbers* have no break inside a session. Every run of not-completed
  blocks that is followed by a completed one has missing numbers.

**Inferred**

- *The size measure was the number of blocks.* It reproduces the selection in
  all five boroughs, for 4-13% of random starts. With `trees_2005` no start
  does in any borough, and in Staten Island a neighbourhood that must be taken
  outright is absent.
- *Sessions were lost in all neighbourhoods* (2 to 16 blocks each), at about
  2.5% per record. The share completed falls from 90% for blocks with 0 trees
  in 2005 to 61% above 30. The per-record model predicts this fall (89% to 65%)
  and roughly the sizes of the gaps, so no passing over is needed to explain it.
- *No passing over was found:* no block shows it (previous list, last item).
- *No sign of favouring:* standardised differences in rank of `trees_2005`
  between drawn and all blocks have mean 0.17 and standard deviation 1.05 over
  the 108 neighbourhoods (0 and 1 expected), with a minimum of -2.1.

**Not settled by the files**

- 36 not-completed blocks come after the last completed session of their
  handheld. They are treated as lost, as none of the others was passed over.
- Where 2 to 4 not-completed blocks share a gap (112 gaps), how the missing
  numbers divide between them.
- A single office favouring low counts only slightly could not be told from
  chance.
- How common very large blocks are. One completed block in SI01 has 57 trees,
  56 of them plane; such a block has only about a 24% chance of being
  completed, so it weighs heavily in `planetree_live`.

| quantity | estimate | 95% interval |
|---|---|---|
| live_trees | 469,771 | 457,230 - 482,312 |
| dead_and_stumps | 22,695 | 20,926 - 24,463 |
| mean_dbh_in | 10.99 | 10.75 - 11.23 |
| large_trees | 40,993 | 37,059 - 44,927 |
| poor_condition_pct | 4.72 | 4.09 - 5.35 |
| planetree_live | 60,380 | 52,393 - 68,367 |
| manhattan_live | 58,357 | 55,363 - 61,351 |
| oak_pct | 12.12 | 11.18 - 13.06 |

## 6. Limitations

- Corrections for favoured or passed-over blocks assume the choice depended
  only on `trees_2005`. A choice by what was seen on the street cannot be
  detected or corrected. If every office favours low counts, `large_trees` was
  about 2% too low in simulation.
- The loss correction assumes the same freeze chance for every record of a
  neighbourhood. Very large blocks are rarely completed, so quantities
  concentrated in them, mainly `planetree_live`, are the least certain, and
  their interval covered only 90% in the scenario resembling `season_a`.
- The simulated populations derive from one season and from my own guesses of
  how strong the departures are. The true population may behave differently.
- Only the eight recorded departures are looked for. Wrong species, status or
  ratings, or missed trees, would pass unnoticed.
- The selection of neighbourhoods is systematic, which has no unbiased variance
  estimator; the between-neighbourhood part is a model approximation.
- If the main route fails on unreadable input, the program falls back to plain
  expansion estimates with fixed wide intervals. This was not needed in any
  simulated season.
