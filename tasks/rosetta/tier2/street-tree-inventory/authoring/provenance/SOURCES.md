# Where the inputs come from

## Public sources

1. 2015 Street Tree Census - Tree Data, NYC Department of Parks and Recreation, NYC Open Data.
   https://data.cityofnewyork.us/Environment/2015-Street-Tree-Census-Tree-Data/uvpi-gqnh
   683,788 tree records collected in the field in 2015 and 2016.
2. 2005 Street Tree Census, NYC Department of Parks and Recreation, NYC Open Data.
   https://data.cityofnewyork.us/Environment/2005-Street-Tree-Census/29bw-z7pj
   592,372 tree records.

Both were downloaded through the SODA CSV endpoint in pages of 200,000 rows ordered by record
identifier:

    https://data.cityofnewyork.us/resource/uvpi-gqnh.csv?$select=tree_id,block_id,created_at,tree_dbh,stump_diam,status,health,spc_latin,problems,user_type,borocode,nta,x_sp,y_sp&$order=tree_id&$limit=200000&$offset=0|200000|400000|600000
    https://data.cityofnewyork.us/resource/29bw-z7pj.csv?$select=objectid,tree_dbh,status,borocode,nta,x_sp,y_sp&$order=objectid&$limit=200000&$offset=0|200000|400000

The pages are kept in `raw/` on the author's machine and are left out of the submitted zip because of
their size (128 MB). SHA-256 of each page:

    d2efb1abd92d2e2508dd410bceadf9691ffab4cd16f66b203435cb553385576e  t05_0.csv
    c744e82f848d4af9a629b0bb606a1cfbfb0591680954c62a8ba201d6e9b4e01e  t05_200000.csv
    91a35611357af9ed3a79b5b8f8b0dd64b9921f8601ace4957ea298e9a30d9e1a  t05_400000.csv
    c67f9df16daba9bbc1310bf9cb73370356ba658b7b21e34b1634b31a4a577a72  t15_0.csv
    e24a5480caeeffb87785c7bddedbb881b55507a786086265ef19f05cd6ad7e83  t15_200000.csv
    c2cd9373fb5794396b4765ebad12ef95b0b9836db45cead460bb2142d7799091  t15_400000.csv
    e4beb30e19d5fb8cb9900389e48b2adbeb8b7a0b9284ef52cdb69b10b6b9ae9f  t15_600000.csv

## From census records to the population (`build_population.py`)

- Population: the block faces (`block_id`) whose earliest 2015-census record (`created_at`) is dated
  2015-12-31 or earlier and which have at most 60 records: 74,981 block faces with all 502,356 of their
  tree records. 73 block faces with more than 60 records (parkway and median plantings) are left out;
  with a session lost at a constant rate per saved record such a block face is almost never completed.
  A block face takes the most frequent `nta` of its trees; the borough is read from the first two
  letters of that code.
- `trees_2005`: each 2005 record with valid state-plane coordinates (`x_sp` > 900000, `y_sp` > 100000;
  95.9% of records) is attached to the nearest 2015 tree point (`x_sp`, `y_sp`, feet); if that point is
  within 150 ft the record counts for its block face.
- Tree columns: `status` as published; the diameter is `tree_dbh`, or `stump_diam` for stumps, in whole
  inches; `species` is `spc_latin`; `condition` is `health`.
- `tests/population/` holds the frame and the records; `tests/census_values.csv` holds the eight
  quantities counted over all of them with the published diameters. No analysis enters these values.

## From the population to a season (`tests/seasons.py`)

A season is a function of the population and a seed. Selection follows `environment/data/PROTOCOL.md`:
16/20/28/32/12 neighbourhoods per borough by systematic size-proportional selection after taking the
largest outright, then 60 block faces per neighbourhood. Every value in a season's files is a census
value; the season decides which records appear and applies the eight departures the protocol lists.
Their extent is drawn per season from fixed lists (`draw_params`):

| departure in PROTOCOL.md | what the season does | extent, one value drawn per season |
| --- | --- | --- |
| 1 size measure | stage-1 size is the number of block faces instead of the sum of `trees_2005` | yes or no, equal chances |
| 2 not drawn at random | in a share of the selected neighbourhoods the 60 block faces are drawn without replacement with probability proportional to 1 / (`trees_2005` + c) | share 0, 0.15, 0.3 or 0.5; c 1, 3 or 8 |
| 3 passed over | in a share of the neighbourhoods an assigned block face gets no session with probability min(0.85, `trees_2005` / s) | share 0 (twice as likely), 0.15 or 0.35; s 20, 30 or 45 |
| 4 lost sessions | every record save of a session fails independently with probability q; the session is lost at the first failure and the running numbers it used stay used | q 0, 0.01, 0.02, 0.03 or 0.045 |
| 5 repeat uploads | the records of a share of the completed block faces appear twice, with the same identifiers | share 0, 0.05 or 0.1 |
| 6 circumference | in k neighbourhoods every diameter entry is floor(diameter x pi + 0.5) | k 0 (twice as likely), 2, 5 or 9 |
| 7 centimetres | in k other neighbourhoods every diameter entry is floor(diameter x 2.54 + 0.5) | k 0 (twice as likely), 1, 3 or 6 |
| 8 rating step | every r-th of the other live trees is rated | r 5, 10, 15 or 20 |

Why each is realistic: departures of field staff from a random selection rule are documented in survey
practice (Ngongo et al., PLoS ONE 2015, doi:10.1371/journal.pone.0118025); non-random nonresponse of
inventory plots is a standing problem in forest inventory (Patterson et al. 2012, USDA Forest Service);
the data dictionary of the 2015 census states that crews measured circumference with standard tapes and
that the value was divided by 3.14159 afterwards, so a neighbourhood left in the unit read from the tape
shows what the crews actually entered; repeat submissions and sessions lost by handheld software are
ordinary failures of mobile data collection. The record identifier of a season is the handheld's number
(one per selected neighbourhood, 101 upwards in order of `nta`) followed by a four-digit running number
given when a record is opened; crews take their block faces in order of `block_id`.

Rating: `condition` is kept for every live tree whose true diameter is 18 to 60 in and for every r-th
other live tree (systematic, random start) and blanked for the rest.

## The seasons used (`seeds.py`, `season_params.csv`)

- Example season shipped to the solver (`environment/data/season_a`): seed 20151231 with departures 1,
  4 (q = 0.025) and 5 (share 0.06) and none of the others. 6,480 block faces assigned, 5,547 completed,
  933 lost.
- Calibration seasons: seeds 20150001 to 20150200. Used only to set the hidden limits.
- Held-out seasons: seeds 20160001 to 20160800. The verifier draws them again from the sealed
  population and compares each with its digest in `tests/season_digests.csv` (`make_digests.py`).

`season_params.csv` lists the drawn extents and the numbers of completed, lost and passed-over block
faces of every season (`list_seasons.py`). No seed was chosen by looking at any result. The units of
the hidden limits were measured on the calibration seasons. The held-out range was first 20160001 to
20160400, with a coverage limit of 92%; it was extended to 20160800, with the limit at 93% by the same
rule, to halve the binomial noise of the coverage check, after the first 400 seasons had been analysed.
The reference, the second analysis and every control have the same verdict under both. One earlier draw
of both sets used 0.035 as the largest loss rate. It was replaced during development by the draw above,
with 0.045 as the largest loss rate as in the first specification of the design; trial analyses had been
scored on the earlier draw by then. The seeds stayed the same. The rating steps of a departing season
were first 6 and 8; a program that fixed the step at five then met every limit, so they were widened to
10, 15 and 20 and every season was drawn again with the same seeds. Only the rated trees differ.

To regenerate everything from the census pages: `python3 build_population.py`, `python3 make_digests.py`,
`python3 list_seasons.py`.
