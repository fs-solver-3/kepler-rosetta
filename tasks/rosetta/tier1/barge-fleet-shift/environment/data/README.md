Dredging log of six sites, A to F, which are worked at the same time. At each site one backhoe dredger loads hopper barges. A loaded barge sails to the placement ground of its site, empties, which takes about nine minutes, and sails back to the same dredger. Routes and placement grounds differ from site to site, and a placement ground has room for all barges of its site at once.

All barges are of one type and always leave with a full load. Every barge stayed at its site for the whole period. A dredger loads one barge at a time and takes the barges in the order in which they come alongside. Work goes on round the clock, and the log has no interruptions. The sites had been working in the same way for some time before the log starts. The ground differs from place to place within a site, so loading takes longer in some weeks than in others.

`trip_log.csv` has one row for every load of the 44 weeks.

| Column | Meaning |
|---|---|
| `site` | site, A to F |
| `barge` | name of the barge |
| `alongside_min` | time at which the barge is back at the dredger and ready to be loaded; it may have to wait its turn after that |
| `loading_start_min` | time at which the first bucket goes into the barge |
| `loading_end_min` | time at which the last bucket is in and the barge leaves |

Times are minutes since the start of the log, rounded to whole minutes. The time from `loading_end_min` to the same barge's next `alongside_min` covers sailing out, emptying and sailing back. The log holds no other times.

`sea_state.csv` gives the mean significant wave height in the area for each day of the log, in metres. Day 0 covers minutes 0 to 1439.

`cases.csv` lists the cases to forecast.

| Column | Meaning |
|---|---|
| `case` | name of the case |
| `site` | the site it is about |
| `barges_now` | number of barges the site had throughout the log |
| `barges` | number of barges it has in this case |

A case changes the number of barges at its site and nothing else. The dredger and its crew, the type of barge, the route and the placement ground are those of the log, and the site is worked in the same way by the same rules. Barges that are added are handled like those already there. The other sites play no part in it.

The rate asked for is the expected number of loads completed per week of seven days, once the site has settled with that number of barges. The ground and the effect of the sea are held at their averages over the 44 weeks of the log. Chance differences from load to load and from trip to trip remain. The rate is a long-run value and not the output of a replay of the 44 weeks.

The records are synthetic: they were produced by a simulation of such an operation.
