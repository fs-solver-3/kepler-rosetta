Forecast the weekly output of six dredging sites when the number of barges at a site is changed. At each site one dredger loads barges one after another, and every loaded barge sails to a placement ground, empties and returns to the same dredger. `/app/data/trip_log.csv` records every load at the six sites over 44 weeks, `/app/data/sea_state.csv` gives the wave height for each day of that period, and `/app/data/cases.csv` lists eighteen independent cases, each naming one site and the number of barges it has in that case. The columns are defined in `/app/data/README.md`.

A case changes the number of barges at its site and nothing else: dredger, crew, type of barge, route and placement ground are those of the log, and the site is worked in the same way. For each case, give the expected number of loads the site completes per week in the long run, once it has settled with that number of barges, with the ground and the effect of the sea held at their averages over the log. This is not the output of a replay of the 44 weeks.

Write `/app/forecast.json`, a JSON object of at most 1,000,000 bytes that maps each of the eighteen names in the `case` column to one positive finite number, the loads per week. Each forecast is compared with the true long-run rate using absolute relative error.

Also write `/app/METHODS.md`. Describe the method, the data used, the result behind each claim and the limitations, and keep any speculation separate from what the data show.

You have 28800 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
