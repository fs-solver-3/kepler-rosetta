Reference on the held-out seasons (800 seasons, 32 of 32 checks met):

| quantity | mean error, % | root mean square error, % | coverage, % | mean half-width, % |
| --- | --- | --- | --- | --- |
| `live_trees` | -0.522 | 1.721 | 96.88 | 3.859 |
| `dead_and_stumps` | -0.183 | 4.969 | 96.37 | 10.671 |
| `mean_dbh_in` | -0.074 | 1.311 | 99.38 | 3.666 |
| `large_trees` | -0.728 | 5.489 | 98.50 | 14.262 |
| `poor_condition_pct` | +0.193 | 11.273 | 97.12 | 23.159 |
| `planetree_live` | -0.705 | 5.519 | 97.88 | 12.845 |
| `manhattan_live` | -0.369 | 3.449 | 98.25 | 8.646 |
| `oak_pct` | -0.017 | 4.588 | 97.88 | 10.675 |

Second analysis on the held-out seasons (800 seasons, 32 of 32 checks met):

| quantity | mean error, % | root mean square error, % | coverage, % | mean half-width, % |
| --- | --- | --- | --- | --- |
| `live_trees` | -0.106 | 1.466 | 97.50 | 3.440 |
| `dead_and_stumps` | -0.006 | 4.684 | 95.63 | 9.836 |
| `mean_dbh_in` | +0.035 | 1.274 | 99.25 | 3.366 |
| `large_trees` | -0.240 | 5.370 | 98.12 | 13.337 |
| `poor_condition_pct` | +0.150 | 10.556 | 95.87 | 20.731 |
| `planetree_live` | +0.001 | 5.278 | 97.88 | 12.066 |
| `manhattan_live` | +0.028 | 3.252 | 98.75 | 8.071 |
| `oak_pct` | -0.149 | 4.326 | 97.25 | 9.776 |

Reference on the calibration seasons (200 seasons, 32 of 32 checks met):

| quantity | mean error, % | root mean square error, % | coverage, % | mean half-width, % |
| --- | --- | --- | --- | --- |
| `live_trees` | -0.482 | 1.615 | 97.00 | 3.992 |
| `dead_and_stumps` | +0.007 | 4.677 | 98.00 | 10.570 |
| `mean_dbh_in` | +0.190 | 1.457 | 99.50 | 3.739 |
| `large_trees` | -0.181 | 6.237 | 97.00 | 14.517 |
| `poor_condition_pct` | -0.340 | 11.250 | 96.00 | 22.389 |
| `planetree_live` | -0.523 | 5.893 | 96.50 | 13.292 |
| `manhattan_live` | -0.694 | 3.273 | 98.00 | 8.485 |
| `oak_pct` | +0.206 | 5.008 | 96.50 | 10.772 |

Second analysis on the calibration seasons (200 seasons, 32 of 32 checks met):

| quantity | mean error, % | root mean square error, % | coverage, % | mean half-width, % |
| --- | --- | --- | --- | --- |
| `live_trees` | -0.075 | 1.463 | 97.50 | 3.498 |
| `dead_and_stumps` | +0.212 | 4.557 | 98.00 | 9.809 |
| `mean_dbh_in` | +0.205 | 1.375 | 99.00 | 3.355 |
| `large_trees` | +0.029 | 5.773 | 96.50 | 13.294 |
| `poor_condition_pct` | -0.320 | 10.978 | 94.00 | 20.759 |
| `planetree_live` | -0.105 | 5.829 | 96.50 | 12.132 |
| `manhattan_live` | -0.194 | 3.156 | 98.00 | 7.950 |
| `oak_pct` | +0.206 | 4.798 | 95.00 | 9.881 |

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
