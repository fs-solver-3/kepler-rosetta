Reference on the held-out seasons (800 seasons, 32 of 32 checks met):

| quantity | mean error, % | root mean square error, % | coverage, % | mean half-width, % |
| --- | --- | --- | --- | --- |
| `live_trees` | -0.52 | 1.72 | 96.9 | 3.86 |
| `dead_and_stumps` | -0.18 | 4.97 | 96.4 | 10.67 |
| `mean_dbh_in` | -0.07 | 1.31 | 99.4 | 3.67 |
| `large_trees` | -0.73 | 5.49 | 98.5 | 14.26 |
| `poor_condition_pct` | +0.19 | 11.27 | 97.1 | 23.16 |
| `planetree_live` | -0.70 | 5.52 | 97.9 | 12.85 |
| `manhattan_live` | -0.37 | 3.45 | 98.2 | 8.65 |
| `oak_pct` | -0.02 | 4.59 | 97.9 | 10.68 |

Second analysis on the held-out seasons (800 seasons, 32 of 32 checks met):

| quantity | mean error, % | root mean square error, % | coverage, % | mean half-width, % |
| --- | --- | --- | --- | --- |
| `live_trees` | -0.11 | 1.47 | 97.5 | 3.44 |
| `dead_and_stumps` | -0.01 | 4.68 | 95.6 | 9.84 |
| `mean_dbh_in` | +0.04 | 1.27 | 99.2 | 3.37 |
| `large_trees` | -0.24 | 5.37 | 98.1 | 13.34 |
| `poor_condition_pct` | +0.15 | 10.56 | 95.9 | 20.73 |
| `planetree_live` | +0.00 | 5.28 | 97.9 | 12.07 |
| `manhattan_live` | +0.03 | 3.25 | 98.8 | 8.07 |
| `oak_pct` | -0.15 | 4.33 | 97.2 | 9.78 |

Reference on the calibration seasons (200 seasons, 32 of 32 checks met):

| quantity | mean error, % | root mean square error, % | coverage, % | mean half-width, % |
| --- | --- | --- | --- | --- |
| `live_trees` | -0.48 | 1.61 | 97.0 | 3.99 |
| `dead_and_stumps` | +0.01 | 4.68 | 98.0 | 10.57 |
| `mean_dbh_in` | +0.19 | 1.46 | 99.5 | 3.74 |
| `large_trees` | -0.18 | 6.24 | 97.0 | 14.52 |
| `poor_condition_pct` | -0.34 | 11.25 | 96.0 | 22.39 |
| `planetree_live` | -0.52 | 5.89 | 96.5 | 13.29 |
| `manhattan_live` | -0.69 | 3.27 | 98.0 | 8.48 |
| `oak_pct` | +0.21 | 5.01 | 96.5 | 10.77 |

Second analysis on the calibration seasons (200 seasons, 32 of 32 checks met):

| quantity | mean error, % | root mean square error, % | coverage, % | mean half-width, % |
| --- | --- | --- | --- | --- |
| `live_trees` | -0.07 | 1.46 | 97.5 | 3.50 |
| `dead_and_stumps` | +0.21 | 4.56 | 98.0 | 9.81 |
| `mean_dbh_in` | +0.20 | 1.38 | 99.0 | 3.35 |
| `large_trees` | +0.03 | 5.77 | 96.5 | 13.29 |
| `poor_condition_pct` | -0.32 | 10.98 | 94.0 | 20.76 |
| `planetree_live` | -0.10 | 5.83 | 96.5 | 12.13 |
| `manhattan_live` | -0.19 | 3.16 | 98.0 | 7.95 |
| `oak_pct` | +0.21 | 4.80 | 95.0 | 9.88 |

Controls on the held-out seasons:

| control | checks failed | largest mean error and lowest coverage | checks failed, by measure |
| --- | --- | --- | --- |
| shortcut | 21 | `planetree_live` -10.8% mean error, lowest coverage 41% (`live_trees`) | mean error: live_trees, dead_and_stumps, mean_dbh_in, large_trees, poor_condition_pct, planetree_live, manhattan_live; rms error: live_trees, dead_and_stumps, mean_dbh_in, large_trees, planetree_live, manhattan_live; coverage: live_trees, dead_and_stumps, mean_dbh_in, large_trees, poor_condition_pct, planetree_live, manhattan_live; half width: mean_dbh_in |
| near-copy | 14 | `live_trees` -6.8% mean error, lowest coverage 29% (`live_trees`) | mean error: live_trees, dead_and_stumps, large_trees, planetree_live, manhattan_live; rms error: live_trees, dead_and_stumps, planetree_live, manhattan_live; coverage: live_trees, dead_and_stumps, large_trees, planetree_live, manhattan_live |
| perturbed | 1 | `live_trees` -0.8% mean error, lowest coverage 96% (`live_trees`) | mean error: live_trees |
| published-answer | 8 | `live_trees` +0.0% mean error, lowest coverage 100% (`live_trees`) | half width: live_trees, dead_and_stumps, mean_dbh_in, large_trees, poor_condition_pct, planetree_live, manhattan_live, oak_pct |

The reference with one step left out, on the calibration seasons:

| analysis | checks failed | largest mean error and lowest coverage | checks failed, by measure |
| --- | --- | --- | --- |
| no lost-session weighting | 15 | `live_trees` -6.9% mean error, lowest coverage 29% (`live_trees`) | mean error: live_trees, dead_and_stumps, mean_dbh_in, large_trees, planetree_live, manhattan_live; rms error: live_trees, dead_and_stumps, planetree_live, manhattan_live; coverage: live_trees, dead_and_stumps, large_trees, planetree_live, manhattan_live |
| every not-completed block face taken as a lost session | 3 | `dead_and_stumps` +1.2% mean error, lowest coverage 90% (`live_trees`) | mean error: live_trees; rms error: live_trees; coverage: live_trees |
| diameters as entered | 7 | `large_trees` +18.1% mean error, lowest coverage 54% (`mean_dbh_in`) | mean error: mean_dbh_in, large_trees; rms error: mean_dbh_in, large_trees; coverage: mean_dbh_in, large_trees; half width: mean_dbh_in |
| repeat uploads kept | 15 | `dead_and_stumps` +7.2% mean error, lowest coverage 32% (`live_trees`) | mean error: live_trees, dead_and_stumps, large_trees, planetree_live, manhattan_live; rms error: live_trees, dead_and_stumps, large_trees, planetree_live, manhattan_live; coverage: live_trees, dead_and_stumps, large_trees, planetree_live, manhattan_live |
| stage-1 size measure as written | 1 | `large_trees` -1.7% mean error, lowest coverage 95% (`large_trees`) | mean error: live_trees |
| rating step fixed at five | 2 | `poor_condition_pct` -8.9% mean error, lowest coverage 82% (`poor_condition_pct`) | mean error: poor_condition_pct; coverage: poor_condition_pct |
| block faces taken as drawn at random | 0 | `manhattan_live` -0.7% mean error, lowest coverage 95% (`poor_condition_pct`) | none |
| jackknife with the final weights taken as known | 1 | `manhattan_live` -0.7% mean error, lowest coverage 96% (`poor_condition_pct`) | half width: manhattan_live |
| intervals 15% narrower | 1 | `manhattan_live` -0.7% mean error, lowest coverage 92% (`poor_condition_pct`) | coverage: poor_condition_pct |
| intervals 30% narrower | 5 | `manhattan_live` -0.7% mean error, lowest coverage 86% (`poor_condition_pct`) | coverage: live_trees, dead_and_stumps, large_trees, poor_condition_pct, oak_pct |
