# Street-tree sample inventory: protocol and definitions

This is the written protocol that was issued to the field offices, together
with the definitions of the files and of the quantities to be estimated. It
describes what the central office, the field offices and the crews were
instructed to do. The files are what came back.

## Population

The population is every street-tree record on the block faces listed in
`frame_blocks.csv`: 75,054 block faces in five boroughs, each belonging to one
neighbourhood tabulation area (column `nta`). A block face is one side of a
street between two intersections. A tree record is a live tree, a standing
dead tree or a stump.

`frame_blocks.csv` has one row per block face:

| column | meaning |
| --- | --- |
| `block_id` | block-face identifier |
| `borough` | Manhattan, Bronx, Brooklyn, Queens or Staten Island |
| `nta` | neighbourhood tabulation area code |
| `trees_2005` | number of tree records of the 2005 street-tree census located on this block face |

The 2005 counts come from an older census with its own coverage and
positioning errors. They are known for every block face of the population.

## How the sample was to be selected

Selection was independent in each borough and had two stages.

Stage 1, neighbourhoods. This stage was carried out by the central office,
with a script. The number of neighbourhoods selected was 16 in
Manhattan, 20 in the Bronx, 28 in Brooklyn, 32 in Queens and 12 in Staten
Island. The size of a neighbourhood is the sum of `trees_2005` over its block
faces. With n neighbourhoods to select in a borough, any neighbourhood whose
size was at least (total size of the neighbourhoods not yet taken) / (number
still to select) was taken outright, and this rule was reapplied to the
remaining neighbourhoods until none qualified. The remaining selections were
made among the remaining neighbourhoods by systematic sampling with
probability proportional to size: neighbourhoods were listed in ascending
order of `nta`, sizes were cumulated, and selections were made at a random
start and then at equal steps of (remaining total size) / (remaining number
to select).

Stage 2, block faces. This stage was carried out by the field office of each
selected neighbourhood. The instruction was to draw 60 block faces by simple
random sampling without replacement from the neighbourhood's block faces in
`frame_blocks.csv`, and to assign all of them in a neighbourhood with 60 or
fewer block faces.

`sample_blocks.csv` lists every assigned block face with `block_id`,
`borough`, `nta` and `disposition`. A block face with disposition `completed`
has every one of its tree records in `trees.csv`. Crews submitted the records
of a block face from a handheld device in one upload. A block face with
disposition `not_completed` was assigned but no inventory was obtained for
it, and it has no rows in `trees.csv`. A completed block face can have no
tree records.

## Tree records

`trees.csv` has one row per tree record on a completed block face:

| column | meaning |
| --- | --- |
| `block_id` | block face |
| `tree_id` | record identifier, assigned when the crew's submission was received |
| `status` | `Alive`, `Dead` or `Stump` |
| `dbh_in` | the crew's entry for trunk diameter at breast height, in whole inches (stump diameter for stumps) |
| `species` | Latin name; blank when not identified |
| `condition` | `Good`, `Fair` or `Poor` for rated live trees; blank otherwise |

Crews measured with ordinary measuring tapes. Quantities that use diameter
refer to the diameter of the tree. A tree whose diameter is given as 0, or
whose diameter is above 60 in, is a recording error: it counts as a live tree
but is left out of every quantity that uses diameter.

Condition was rated afterwards by a separate team of arborists, who revisited
the completed block faces with diameter tapes, for a subset of the live trees
only. Every live tree with a diameter from 18 to 60 in was rated. The other live trees were put in one
list, in order of `block_id` and then `tree_id`, and every fifth one was
rated from a random start.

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
