# Sources and assumptions

No measured data are used. The sources below were opened on 2026-12-25 and support the setting and the form of the two dependences. None of them supplies a number used in the simulator.

## The operation and the question

- Boskalis, "Backhoe dredgers": https://boskalis.com/about-us/fleet-and-equipment/dredgers/backhoe-dredgers. An excavator on a pontoon held by three spuds fills a barge moored alongside, which then takes the material to its destination.
- IADC, "Backhoe Dredgers": https://www.iadc-dredging.com/?p=103454. Output depends on the working method, the conditions and the material; hard soil, boulders and debris affect it.
- G. de Boer, J. P. van Halem, M. van Koningsveld, F. Baart, A. de Niet, L. Moth, F. Klein Schaarsberg, A. Sepehri (2023), "Simulating for sustainability: Alternative operating strategies for energy efficiency", Terra et Aqua 170: https://repository.tudelft.nl/file/File_d283da67-0f12-44af-9ef0-6b031c2163bb. The planning question "one dredger, how many barges" and its usual tool, a discrete-event simulation of the cycle.

## Times that depend on load or on earlier waiting

- M. Delasay, A. Ingolfsson, B. Kolfal, K. Schultz (2019), "Load effect on service times", European Journal of Operational Research 279(3), 673-686; author's preprint: https://sites.ualberta.ca/~aingolfs/~/documents/LEST_EJOR_Dec18.pdf. Service times depend on load. "Extended load", the history of load, changes service speed. The reviewed studies find effects in both directions.
- A. Senss, O. Canbulat, D. Uzun, S. A. Gunbeyaz, O. Turan (2023), "Just in time vessel arrival system for dry bulk carriers", Journal of Shipping and Trade 8:12: https://strathprints.strath.ac.uk/86618/1/Senss_etal_JST_2023_Just_in_time_vessel_arrival_system.pdf. Ships that would have to queue can turn the waiting time into slower sailing.
- Safety+Health Magazine, 23 September 2024, "'Detention time' leads truckers to drive faster, report shows": https://safetyandhealthmagazine.com/articles/25984-detention-time-leads-truckers-to-drive-faster-report-shows. Speed on the road depends on waiting at a facility and on the waiting that drivers expect. The direction is the opposite of the one simulated here: detained drivers went faster. The underlying report was not opened.

## Work that is put off while the server is busy

- Y. Levy, U. Yechiali (1975), "Utilization of Idle Time in an M/G/1 Queueing System", Management Science 22(2), 202-211 (abstract read): https://ideas.repec.org/a/inm/ormnsc/v22y1975i2p202-211.html. The server uses idle time for secondary work.
- G. Hanukov, T. Avinadav, T. Chernonog, U. Spiegel, U. Yechiali, "Improving Efficiency in Queueing Systems by Utilizing the Server's Idle Time" (author's manuscript): https://www.tau.ac.il/~uriy/Papers/utilization-1.pdf. Reviews models in which idle time goes to ancillary duties.
- Tractian, "Deferred Maintenance: Definition, Costs and Risks" (a vendor's glossary): https://tractian.com/en/glossary/deferred-maintenance. When demand is high, maintenance is put off; it is best scheduled in periods of low production.

## Assumptions of the simulator without a source

No source was found that measures either dependence on a dredging site. The following are assumptions, chosen to be plausible in form and to matter for the forecasts:

- a master's trip becomes longer in proportion to the running average of the master's own waits, with a weight of 1/15 per trip, by 0.60 to 0.85 minutes per minute of average wait, and by at most 80 % of the free sailing time;
- a crew does a fixed share (0.10 to 0.20) of the outstanding upkeep at each changeover, and waiting time works it off minute by minute;
- the upkeep per load: 28 to 38 % of the loading time in hard ground at a sheltered site, 1 to 5 % in soft ground at an exposed one, 4 to 10 % at the crowded sites.
