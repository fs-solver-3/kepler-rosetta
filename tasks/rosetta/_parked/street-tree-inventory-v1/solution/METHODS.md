# Methods

## Data used

All three tables in `/app/data` and the written protocol. 6,480 block faces are assigned in 108 neighbourhoods, 60 in each; 5,433 are completed and 1,047 have no inventory. `trees.csv` has 33,635 rows. 2,536 rows were set aside as repeat uploads (below), leaving 31,099 records: 29,493 live trees and 1,606 dead trees or stumps. 10,009 live trees carry a condition rating. Diameter entries in six neighbourhoods were converted (below). Nothing else was changed.

## Checks of the files against the protocol

Stage 1 (observed, contradicts the protocol). The protocol's draw is deterministic up to one random start per borough, so it can be replayed. With neighbourhood size taken as the sum of `trees_2005`, as written, no start reproduces the selected neighbourhoods in any borough: the selected ones do not fall one per step of the cumulated sizes. With size taken as the number of block faces of the neighbourhood, a start exists in all five boroughs and the 21 neighbourhoods that must be taken are all present. I conclude that the central office's script used the block-face count as the size, and used the selection probabilities of that measure. On this sample the 29 neighbourhoods that the written measure would take outright all happen to be selected, so that simpler check does not reveal the difference.

Repeat uploads (observed). Record identifiers run up to 542,570 and then resume at 800,001. Every one of the 2,536 rows from 800,001 on is an exact copy (status, entry, species, rating) of a row of the same block face with a lower identifier; they cover 435 block faces completely. I treat them as second uploads of those block faces and set them aside. Left in, they add about 8% to every count.

Stage 2 (observed, contradicts the protocol). Under simple random sampling the assigned block faces of a neighbourhood should resemble its frame. Comparing the mean of log(1 + 2005 count) of the assigned block faces with the frame mean of the same neighbourhood gives a z-score below -3 in 26 of 108 neighbourhoods and at most +2.0 anywhere; under the protocol about 0.1 neighbourhoods would fall below -3. In those neighbourhoods sparsely planted block faces are over-represented. Which offices did this, and by what rule, is not recorded; the list is an inference.

Completion (observed). The completed share falls with the 2005 count: 96% at a count of 0, 87% at 1 to 5, 74% at 6 to 10, 51% at 11 to 20 and 35% above 20.

Diameter entries (observed, contradicts the protocol). In six neighbourhoods (BX35, MN01, MN12, QN20, QN37, SI45; 1,884 records) every non-zero entry is one of 3, 6, 9, 13, 16, 19, 22, ..., the whole-inch circumferences round(pi k) of trees with whole-inch diameters k. In the other 102 neighbourhoods between 24% and 40% of entries are of that form. The same six neighbourhoods hold 244 of the 250 entries above 60, and most of their live trees entered as 18 to 56 are unrated, which contradicts the rating rule unless the entries are circumferences. I conclude that these crews entered the tape reading and converted the entries to diameter, round(entry / pi). After conversion every live tree of 18 to 60 in is rated in these neighbourhoods too. 8 live trees then have a diameter of 0 or above 60 in and are left out of the diameter quantities as the protocol says.

Rating subsample (observed). Every live tree of 18 to 60 in is rated; of the others, every fifth in file order once the repeat uploads are removed.

## Weights

Stage-1 weight: the inverse of the selection probability under the block-face-count size measure. Block faces are not weighted by the nominal stage-2 fraction, because stage 2 was not carried out as written in part of the sample. The completed block faces are instead calibrated to the frame itself, whose block-face counts are known for every selected neighbourhood: starting from (stage-1 weight) x (frame block faces / completed block faces of the neighbourhood), the weights are raked until they reproduce the stage-1-weighted frame counts on three margins: neighbourhood by coarse 2005-count class (0, 1-4, 5-12, 13+; 320 cells after merging cells with fewer than 6 completed block faces), borough by fine class (13 classes; 40 cells after merging those under 40), and citywide classes that split block faces of more than 20 trees further (21-25, 26-30, 31-40, 41-55, 56-80, over 80; 4 cells after merging those under 12). This corrects in one step for block faces not drawn at random and for block faces without an inventory, provided both depend on the block face only through its 2005 count, neighbourhood and borough.

Rated trees get weight 1 (18 to 60 in) or 5 (others).

## Estimates and denominators

Totals are weighted sums of block-face totals. `mean_dbh_in`: weighted sum of diameters over weighted number of live trees with a diameter of 1 to 60 in. `poor_condition_pct`: weighted number of rated trees in poor condition over weighted number of rated trees, both with the rating weights. `oak_pct`: weighted number of live trees whose species starts with `Quercus` over weighted number of all live trees, including those with a blank species. `large_trees`: live trees with a diameter of 24 to 60 in.

## Intervals

Stratified delete-one jackknife: neighbourhoods are the units within a borough; each neighbourhood taken with probability 1 is its own stratum with its completed block faces as units and a finite-population factor. The calibration, including its frame targets, is repeated in every replicate, so the intervals carry the variability of the adjustment. Interval: estimate plus or minus the t quantile times the jackknife standard error.

## Limitations

- The stage-1 conclusion is an inference from the replay. It is strong, since a start must exist in five boroughs at once, but the files do not state which measure the script used.
- The repeat uploads are identified by exact copies in a separate identifier range. A block face uploaded twice with an edit between the uploads would not be caught; none of the late rows differs from an earlier row.
- Inferred, not observed: that selection and completion depend on a block face only through its 2005 count, neighbourhood and borough. If offices or crews also avoided block faces for reasons tied to today's trees, the totals are biased and the intervals do not show it. The files cannot settle this, since nothing is known about block faces without an inventory beyond the frame.
- Block faces with more than 30 trees in 2005 are rare among completed ones (a few dozen in all), so the correction at the dense end rests on little data; totals may be slightly low.
- The circumference conversion is an inference from the pattern of entries, not something the files state. If it is right it is exact, because round(pi k) maps back to k for every whole-inch diameter. A crew that mixed both units within one neighbourhood would not be caught by a neighbourhood-level test; no neighbourhood shows a share of such entries between 40% and 100%.
- Systematic selection of neighbourhoods is treated as with-replacement sampling in the variance, which tends to overstate it.
- `manhattan_live` rests on 16 neighbourhoods and has the least stable interval.
