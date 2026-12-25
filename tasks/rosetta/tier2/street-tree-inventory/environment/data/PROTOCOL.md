# Street-tree sample inventory: protocol and definitions

This is the written protocol that is issued to the field offices every season,
together with the definitions of the files and of the quantities to be
estimated, and a list of the departures from the protocol that audits of
earlier seasons recorded. It describes what the central office, the field
offices, the crews and the rating team are instructed to do. A season's files
are what came back.

## Population

The population is every street-tree record on the block faces listed in
`frame_blocks.csv`: 74,981 block faces in five boroughs, each belonging to one
neighbourhood tabulation area (column `nta`). A block face is one side of a
street between two intersections. A tree record is a live tree, a standing
dead tree or a stump. The population is the same every season.

`frame_blocks.csv` has one row per block face:

| column | meaning |
| --- | --- |
| `block_id` | block-face identifier |
| `borough` | Manhattan, Bronx, Brooklyn, Queens or Staten Island |
| `nta` | neighbourhood tabulation area code |
| `trees_2005` | number of tree records of the 2005 street-tree census located on this block face |

The 2005 counts come from an older census with its own coverage and
positioning errors. They are known for every block face of the population.

## How the sample is selected

Selection is independent in each borough and has two stages.

Stage 1, neighbourhoods. This stage is carried out by the central office,
with a script. The number of neighbourhoods selected is 16 in
Manhattan, 20 in the Bronx, 28 in Brooklyn, 32 in Queens and 12 in Staten
Island. The size of a neighbourhood is the sum of `trees_2005` over its block
faces. With n neighbourhoods to select in a borough, any neighbourhood whose
size is at least (total size of the neighbourhoods not yet taken) / (number
still to select) is taken outright, and this rule is reapplied to the
remaining neighbourhoods until none qualifies. The remaining selections are
made among the remaining neighbourhoods by systematic sampling with
probability proportional to size: neighbourhoods are listed in ascending
order of `nta`, sizes are cumulated, and selections are made at a random
start and then at equal steps of (remaining total size) / (remaining number
to select).

Stage 2, block faces. This stage is carried out by the field office of each
selected neighbourhood. The instruction is to draw 60 block faces by simple
random sampling without replacement from the neighbourhood's block faces in
`frame_blocks.csv`, and to assign all of them in a neighbourhood with 60 or
fewer block faces.

## Fieldwork

`sample_blocks.csv` lists every assigned block face with `block_id`,
`borough`, `nta` and `disposition`. Each field office has one handheld
device. Its crews work through the assigned block faces of the neighbourhood
in order of `block_id`, opening one session on the handheld for each block
face and entering its trees one after another. A session is closed when the
last tree of the block face has been entered, and a closed session is
uploaded in one piece. A block face with disposition `completed` has every
one of its tree records in `trees.csv`. A block face with disposition
`not_completed` was assigned but no closed session was received for it; it is
not visited again and it has no rows in `trees.csv`.

## Tree records

`trees.csv` has one row per tree record on a completed block face:

| column | meaning |
| --- | --- |
| `block_id` | block face |
| `tree_id` | record identifier: the three-digit number of the handheld followed by the four-digit running number that the handheld gave the record when it was opened |
| `status` | `Alive`, `Dead` or `Stump` |
| `dbh_in` | the crew's entry for trunk diameter at breast height, in whole inches (stump diameter for stumps) |
| `species` | Latin name; blank when not identified |
| `condition` | `Good`, `Fair` or `Poor` for rated live trees; blank otherwise |

Crews measure with ordinary measuring tapes graduated in inches. Quantities that use diameter
refer to the diameter of the tree. A tree whose diameter is given as 0, or
whose diameter is above 60 in, is a recording error: it counts as a live tree
but is left out of every quantity that uses diameter.

Condition is rated afterwards by a separate team of arborists, who revisit
the completed block faces with diameter tapes, for a subset of the live trees
only. Every live tree with a diameter from 18 to 60 in is rated. The other live trees are put in one
list, in order of `block_id` and then `tree_id`, and every fifth one is
rated from a random start.

## Departures recorded in earlier seasons

Audits of earlier seasons recorded the departures below. In a given season
each of them may be absent or present, in few places or in many.

1. The central office's selection script took the number of block faces of a
   neighbourhood as its size instead of the sum of `trees_2005`. Nothing else
   in stage 1 changed.
2. A field office did not draw its block faces at random and favoured block
   faces with few trees on the 2005 list.
3. A field office did not send its crew to every assigned block face and
   passed over block faces with many trees on the 2005 list. No session is
   opened for a block face that is passed over.
4. A session was lost before it was closed: the handheld froze while a record
   was being saved, and nothing of the session could be recovered. The
   running numbers the session had used are not used again.
5. A closed session was uploaded twice, and its records are in `trees.csv`
   twice.
6. The crews of a neighbourhood entered the tape reading around the trunk,
   the circumference in inches, in place of the diameter, for every record of
   the season.
7. The crews of a neighbourhood worked with tapes graduated in centimetres
   and entered the diameter in centimetres, for every record of the season.
8. The rating team rated every tenth, fifteenth or twentieth of the other
   live trees instead of every fifth.

## Quantities

All eight refer to the whole population defined above.

| name | definition |
| --- | --- |
| `live_trees` | number of live trees |
| `dead_and_stumps` | number of dead trees plus stumps |
| `mean_dbh_in` | mean diameter, in inches, of live trees with a diameter from 1 to 60 in |
| `large_trees` | number of live trees with a diameter from 24 to 60 in |
| `poor_condition_pct` | percentage of live trees whose condition is `Poor`, had every live tree been rated |
| `planetree_live` | number of live trees of species `Platanus x acerifolia` |
| `manhattan_live` | number of live trees in Manhattan |
| `oak_pct` | percentage of all live trees whose species name starts with `Quercus` |
