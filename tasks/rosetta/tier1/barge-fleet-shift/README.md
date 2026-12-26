# Weekly output of dredging sites with another number of barges

A contractor works at six dredging sites. Each has one dredger and its own barges. From a log of 42,242 loads over 44 weeks, the task asks for the long-run number of loads per week in eighteen cases, each of which gives one site another number of barges.

**The records are synthetic.** `authoring/provenance/generate.py` simulates the six sites; no measured data are used. The operation and the planning question are real, and the cycle, the queue at the dredger, weekly changes of ground and daily sea state are modelled as planners describe them. The sizes of the two dependences below are assumptions (`authoring/provenance/SOURCES.md`).

## Difficulty

Fleet planners and estimators of dredging contractors do this work, and the same question arises for haul trucks and other closed fleets. The usual model has one server and n customers that return after a trip, with times taken from the log. It reproduces today's output at all six sites within 0.2 %. Its forecasts for the cases are wrong by up to 25 %.

The log shows each site with one number of barges only. Two of its averages are averages over that particular state of the site, and they change with the fleet:

- **Trips depend on earlier waiting.** The trip of a barge gets longer after its recent trips have met long waits. At the three crowded sites (A, C, D) the mean sailing time therefore contains, by the reference's estimate, 56 to 88 minutes that largely disappear with few barges. The weekly means show it: sailing time follows loading time with correlations of 0.87, 0.89 and 0.76, although harder ground should not slow a barge under way. The wait before the same load explains little of it, so the memory has to be found.
- **Pauses depend on unbroken work.** Upkeep that can wait is done while no barge is there. With more barges those gaps vanish and all of it falls into the pauses between two barges. At site B the mean pause rises with the number of loads since the last gap: 9.7, 11.3, 12.8 and 13.7 minutes for 0, 1, 2 and 3 to 5 loads. The forecast needs the level for a dredger that never waits, which the log does not reach.

The two act on different cases, so finding one is not enough. Neither is hidden from an analyst who asks whether trip and pause times depend on how busy a site has been. **Only site B tests the second dependence**: at the exposed sites E and F the upkeep is small, and at the crowded sites it is part of every pause in the log.

## Reference solution

`solution/solve.py` works from the shipped files alone.

1. It reconstructs loading time, pause, gap, wait and time away for every load.
2. It regresses time away on the running average of the barge's own waits and on the sea effect. One memory is chosen for all sites (1/15 per trip on these records).
3. At sites whose dredger often has no barge, it fits the pause as an ordinary part plus a share of an account that grows with every load and shrinks in gaps. It uses least absolute deviations, and keeps the account only when the gain is clear (site B).
4. It simulates the closed loop for every case and writes the forecasts and `METHODS.md`.

A known weakness is that the upkeep at the crowded sites cannot be separated from the ordinary pause. Forecasts with few barges there come out 1 to 4 % low.

## Verification

**Truth.** `authoring/provenance/truth.py` simulates the law that made the records, with the ground and the sea effect at their averages over the log. That is the rate the task defines. The Monte Carlo standard error is at most 0.022 % of the rate on every case. A second simulator that shares no simulation code agrees within 0.09 %. If ground and sea kept varying around the same averages, the rates would differ by at most 0.60 %, which is why the task says that they are held.

**Checks.** `tests/test_outputs.py` has one test per case and needs all eighteen to pass. Each forecast must be a positive finite number within 7.8 % of the reference rate. The task names the measure and does not state the limit.

**Limit.** It was fixed before the shipped records were drawn, from records with noise seeds 11 to 18: the geometric middle between the worst error of two correct methods (0.046) and the smallest worst error of a wrong one (0.132). It has not been moved since (`authoring/evidence/limit_basis.txt`).

**Two correct methods on new records.** `authoring/evidence/independent.py` shares no code with the reference. It uses a free response to waits up to 45 trips back, another release law, a loss over seven quantiles and its own event-by-event simulator. The seeds and the rule were written down before the runs, each seed was run once through `tests/test_outputs.py`, and nothing was tuned afterwards (`authoring/evidence/new_seeds/`). The table gives the largest absolute relative error of the eighteen cases.

| Records | Reference | Independent method | Shortcut control | Near-copy control |
|---|---|---|---|---|
| shipped (noise seed 31) | 0.039 | 0.051 | 0.254 | 0.250 |
| noise seed 51 | 0.038 | 0.039 | 0.253 | 0.250 |
| noise seed 52 | 0.033 | 0.034 | 0.256 | 0.253 |
| noise seed 53 | 0.028 | 0.030 | 0.255 | 0.253 |
| noise seed 54 | 0.035 | 0.037 | 0.254 | 0.249 |
| noise seed 55 | 0.029 | 0.032 | 0.255 | 0.252 |
| noise seed 56 | 0.031 | 0.030 | 0.248 | 0.245 |
| noise seed 57 | 0.032 | 0.033 | 0.249 | 0.246 |
| noise seed 58 | 0.031 | 0.043 | 0.256 | 0.253 |
| noise seed 59 | 0.037 | 0.037 | 0.260 | 0.256 |
| noise seed 60 | 0.046 | 0.033 | 0.248 | 0.246 |

The reference passed on 10 of the 10 new sets and the independent method on 10. Both controls failed on all of them.

**Wrong methods on the shipped records** (`authoring/evidence/alternatives.py`):

| Method | Largest error | Cases outside the limit |
|---|---|---|
| usual queue, times from the log | 0.254 | 12 |
| trip against the wait before the same load | 0.216 | 12 |
| trip by last wait, pause by queue length | 0.235 | 12 |
| only the trip dependence right | 0.249 | 3 |
| only the put-off work right | 0.243 | 9 |
| trip dependence right, pause borrowed from the crowded sites | 0.188 to 0.257 | 3 or 4 |
| trip dependence right, pause from a quantile (75 to 99 %) | 0.160 to 0.446 | 3 to 9 |
| trip dependence right, pause from regressions on recent gaps | 0.206 to 0.239 | 3 |
| hand rules with fixed discounts | 0.147 to 0.371 | 7 to 15 |

The full list has 31 wrong methods and the nearest gives 0.147. Five simple means over unbroken work also fail (0.167 to 0.229). One constant for all cases lies within the limit on at most 7 of the 18.

**A result to know about.** After these results were known, four curves with a fitted memory were tried for the pause, with the trip dependence right. Three fail (0.150 or more on the shipped records). A saturating curve in the number of loads since the last gap passes on the shipped records (0.057) and on 2 of 8 other noise seeds (0.026, 0.034; the others 0.129 to 0.500), because its level is poorly determined. It was ruled a simpler way of finding the dependence and not a wrong method, since it rests on pauses that lengthen over unbroken work. That ruling was made after the result was seen, and neither the records nor the limit was changed.

**Controls.** `shortcut` takes the smaller of fleet capacity and dredger capacity from mean times. `near-copy` is the reference without the put-off work and fails at site B. `perturbed` is the reference with one forecast moved to 8.0 % above its rate, and only the test of that case rejects it.

**History.** The first design of the second dependence failed: a high quantile of the pauses could stand in for it. It was redesigned once. The six sites were selected from one hundred screened sets, as `authoring/provenance/DATA.md` describes.

## References

Operation and question: Boskalis and IADC pages on backhoe dredgers; de Boer et al. (2023), Terra et Aqua 170. Times that depend on load: Delasay, Ingolfsson, Kolfal and Schultz (2019), European Journal of Operational Research 279(3); Senss et al. (2023), Journal of Shipping and Trade 8:12. Work done in idle time or put off when busy: Levy and Yechiali (1975), Management Science 22(2); Hanukov et al. on using the server's idle time; a maintenance glossary. Links, and what was taken from each, are in `authoring/provenance/SOURCES.md`.
