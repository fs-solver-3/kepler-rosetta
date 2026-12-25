# Methods

`estimate.py` reads the three files of a season, looks for each departure the protocol lists, corrects
what it finds, weights the completed block faces to the population and writes eight estimates with 95%
intervals. Nothing in it is specific to `season_a`.

## Data

Only the three files of the season: `frame_blocks.csv` (74,981 block faces in 188 neighbourhoods, with
the 2005 count of each), `sample_blocks.csv` (the assigned block faces and their disposition) and
`trees.csv` (the records of the completed block faces). No outside data.

## Checks against the protocol and what follows from each

| departure | how the program decides | what it does |
| --- | --- | --- |
| 1 size measure of stage 1 | The stage-1 draw has one random start per borough. For each size measure the program asks in how many boroughs some start reproduces exactly the selected neighbourhoods, and takes the measure that fits more boroughs. | First-stage probabilities are computed from that measure, with the protocol's rule for neighbourhoods taken outright. |
| 2 block faces not drawn at random | Not decided office by office. | Every assigned block face, completed or not, is weighted to the frame: neighbourhood expansion, then raking to the frame's block-face counts by neighbourhood x four classes of the 2005 count, borough x thirteen classes, and citywide classes above 20. This needs only the 2005 count, which is known for all assigned block faces, and leaves a random draw unchanged up to sampling noise. |
| 3 block faces passed over | A run of not-completed block faces between two completed ones that used fewer running numbers than it has block faces contains at least one block face for which no session was opened. An office with such a run is treated as passing block faces over. | In those offices the completed block faces are scaled, within classes of the 2005 count pooled over these offices, to the weighted number of assigned block faces. Passing over depends on the 2005 count, so this is a class adjustment. |
| 4 lost sessions | The running numbers used between two completed block faces and not present in `trees.csv` are the records opened in lost sessions. | Section "Lost sessions". |
| 5 repeat uploads | Rows that repeat an earlier row in every column, identifier included. | The repeats are dropped before anything else. |
| 6, 7 circumference, centimetres | Per neighbourhood: if at least 97% of the positive entries lie on the lattice of round(pi k), or of round(2.54 k), the unit is a candidate; among inches and the candidates the program takes the one under which the fewest live trees of 18 to 60 in are unrated (all of them must be rated). | Every entry of the neighbourhood is divided by pi or 2.54 and rounded to a whole inch; the conversion is exact because the entries were whole numbers. |
| 8 rating step | Not assumed. | Rated trees of 18 to 60 in have weight 1; the other rated live trees have weight (other live trees) / (rated other live trees). |

Records set aside or corrected: repeat uploads (dropped), entries of neighbourhoods in another unit
(converted). After conversion a live tree with diameter 0 or above 60 in counts as a live tree and is left
out of `mean_dbh_in` and `large_trees`, as the protocol says.

## Lost sessions

A session is lost when a record is being saved, so a block face with y records is completed with
probability (1 - q)^y: the completed block faces under-represent heavily planted ones, also among block
faces with the same 2005 count. The loss rate q is estimated as lost sessions divided by records opened,
in the offices that passed nothing over: records opened are the records of completed block faces plus the
numbers used in the holes; sessions lost after an office's last completed block face leave no visible
hole and are given the average hole of the other lost sessions. A completed block face with y records is
then weighted by (1 - q)^-y. Its trees are not imputed.

## Estimator

Weight of a completed block face = weight of an assigned block face (departure 2) x (1 - q)^-y x the
passing-over factor of its office where one applies. These weights are finally scaled, within borough x
class of the 2005 count, to the known number of block faces of the whole population in that cell. Totals
are weighted sums over completed block faces.

Denominators: `mean_dbh_in` is the weighted sum of diameters over the weighted number of live trees with
a diameter from 1 to 60 in. `poor_condition_pct` is the weighted number of rated trees in poor condition
over the weighted number of rated trees, each rated tree carrying its rating weight, so it estimates the
share among all live trees had all been rated. `oak_pct` is over all live trees, including those with a
blank species. Block faces without an inventory contribute no tree data; they enter through the weights
only. Unrated trees are represented by the rated trees of their group.

## Intervals

Jackknife. Within a borough one neighbourhood is deleted at a time and the others are reweighted; in a
neighbourhood taken with certainty its block faces are split at random into six groups and one group is
deleted at a time, with a finite-population factor. Every step that uses the data is repeated in each
replicate: the raking, the loss rate, the passing-over factors and the final calibration. This carries
the uncertainty of the estimated loss rate and weights into the interval, and also the stabilising effect
of the calibration to known totals: reusing the final weights in every replicate ignores both, and on
season_a it gives an interval for `live_trees` 44% wider. The interval is
estimate x exp(+/- t x relative standard error), with Satterthwaite degrees of freedom computed from the
strata's contributions, so that `manhattan_live`, which rests on the Manhattan neighbourhoods only, gets
few degrees of freedom. The log scale is used because every quantity is positive and its estimator is
skewed to the right.

## season_a

Observed:

- 6,480 block faces assigned in 108 neighbourhoods; 5,547 completed, 933 not.
- 1,802 rows repeat an earlier row exactly; they belong to 333 block faces, each uploaded twice. 32,829
  records remain.
- With the sum of `trees_2005` as size no random start reproduces the selected neighbourhoods in any of
  the five boroughs; with the number of block faces one does in all five.
- 897 not-completed block faces lie between completed ones, in 766 runs; 4,593 running numbers were used
  in those runs and no run used fewer numbers than it has block faces. The other 36 follow their office's
  last completed block face.
- All 5,803 live trees entered as 18 to 60 in are rated. Of the 25,440 other live trees 5,088 are rated,
  one in 5.0.
- No neighbourhood has its entries on the circumference or centimetre lattice.
- 19 live trees have diameter 0 and 10 have a diameter above 60 in.
- Completion falls with the 2005 count: 90% at 0, 89% at 1 to 5, 81% at 6 to 15, 71% at 16 or more.

Inferred:

- Departure 1 is present (replay of the draw), departure 5 is present (repeated identifiers).
- Departure 4 is present in every office; the loss rate is 0.0248 per opened record. The mean number of
  records per completed block face is 5.92; weighted by (1 - q)^-y it is 6.61.
- Departures 3, 6, 7 and 8 are absent. The files give no office-by-office verdict on departure 2; the
  weighting does not need one.

Not settled by the files: whether the 36 trailing block faces were lost or passed over (taken as lost);
the number of records on any block face without an inventory; the true diameter of the 29 recording
errors.

| quantity | estimate | 95% interval |
| --- | --- | --- |
| `live_trees` | 475,137 | 457,082 to 493,905 |
| `dead_and_stumps` | 23,175 | 21,203 to 25,331 |
| `mean_dbh_in` | 10.92 | 10.53 to 11.33 |
| `large_trees` | 40,075 | 34,738 to 46,233 |
| `poor_condition_pct` | 4.61 | 4.06 to 5.24 |
| `planetree_live` | 61,362 | 50,490 to 74,576 |
| `manhattan_live` | 58,151 | 55,238 to 61,218 |
| `oak_pct` | 12.10 | 10.97 to 13.34 |

## Limitations

- The loss correction assumes one loss rate per saved record for all handhelds and that a loss does not
  depend on what is being recorded. With a high loss rate the largest completed block faces carry large
  weights and the estimates become unstable.
- Passing over and non-random selection are assumed to depend on the 2005 count only, as the protocol
  describes them. A preference tied to something else on the street is not corrected.
- An office that passed over few block faces, each next to a lost session with enough numbers, is not
  recognised; its passed-over block faces are then counted as lost sessions.
- The jackknife treats the systematic stage-1 draw as if neighbourhoods were drawn with replacement,
  which overstates the variance somewhat when many neighbourhoods of a borough are selected.
- A neighbourhood with fewer than twelve positive diameter entries is left in inches.
