# How the records and the reference rates were made

`generate.py` is the simulator and writes the three CSV files byte for byte: `python3 generate.py <folder>`. The parameters of the six sites come from instance seed 305 and the shipped records from noise seed 31. `truth.py` computes the reference rates and `reference_rates.txt` is its output.

## How the six sites were chosen

A set of six sites was wanted on which simpler forecasts are clearly wrong. One hundred parameter sets (instances 300 to 399) were screened with exact parameters and without any estimate from records. On 74 of them all 29 screened alternatives missed by more than 0.107. Instance 305, whose nearest alternative was furthest off (0.162), was taken by a rule written down before the screen. The set is therefore selected and not typical. Parameter ranges had been developed on other instances (200 to 229). The screening programs are not included.

## History of the design

An earlier design was given up. Its upkeep was held back up to a fixed amount, and a high quantile of the pause (95 or 99 %) then stood in for it: with the trip dependence right, those forecasts came within 0.050 to 0.117 on eight of eight noise seeds. The upkeep was redesigned to the present law, in which every changeover does a share of what is outstanding. The dependence of the trip on earlier waits was kept.

## Reference rates

The rate is the expected number of loads per week with the ground factor at one and the sea factor at its average over the 308 days of the log, which is how the task defines it. Each of 400 independent copies of a site is settled for 2,500 loads and timed over 3,500. The standard error is at most 0.022 % of the rate. A second simulator (`authoring/evidence/second_simulator.py`) agrees within 0.09 % on all eighteen cases.

If the ground and the sea kept varying around the same averages, the rates would differ by at most 0.60 % (`authoring/evidence/varying_conditions.txt`). The task therefore says that they are held at their averages.

The rates were first computed with fewer loads and with the sea effect on the free sailing time only, although the records apply it to the whole trip. They were recomputed with the law of the records after the limit had been fixed. The largest change of a rate was 0.15 %, and the limit stayed the same.
