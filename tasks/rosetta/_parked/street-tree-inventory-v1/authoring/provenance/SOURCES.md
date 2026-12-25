# Where the inputs come from

## Public sources

1. 2015 Street Tree Census - Tree Data, NYC Department of Parks and Recreation, NYC Open Data.
   https://data.cityofnewyork.us/Environment/2015-Street-Tree-Census-Tree-Data/uvpi-gqnh
   683,788 tree records collected in the field in 2015 and 2016.
2. 2005 Street Tree Census, NYC Department of Parks and Recreation, NYC Open Data.
   https://data.cityofnewyork.us/Environment/2005-Street-Tree-Census/29bw-z7pj
   592,372 tree records.

Both were downloaded on 2026-12-24 through the SODA CSV endpoint in pages of
200,000 rows ordered by record identifier:

    https://data.cityofnewyork.us/resource/uvpi-gqnh.csv?$select=tree_id,block_id,created_at,tree_dbh,stump_diam,status,health,spc_latin,problems,user_type,borocode,nta,x_sp,y_sp&$order=tree_id&$limit=200000&$offset=0|200000|400000|600000
    https://data.cityofnewyork.us/resource/29bw-z7pj.csv?$select=objectid,tree_dbh,status,borocode,nta,x_sp,y_sp&$order=objectid&$limit=200000&$offset=0|200000|400000

The pages are kept in `raw/` on the author's machine and are left out of the
submitted zip because of their size (128 MB). SHA-256 of each page:

    d2efb1abd92d2e2508dd410bceadf9691ffab4cd16f66b203435cb553385576e  t05_0.csv
    c744e82f848d4af9a629b0bb606a1cfbfb0591680954c62a8ba201d6e9b4e01e  t05_200000.csv
    91a35611357af9ed3a79b5b8f8b0dd64b9921f8601ace4957ea298e9a30d9e1a  t05_400000.csv
    c67f9df16daba9bbc1310bf9cb73370356ba658b7b21e34b1634b31a4a577a72  t15_0.csv
    e24a5480caeeffb87785c7bddedbb881b55507a786086265ef19f05cd6ad7e83  t15_200000.csv
    c2cd9373fb5794396b4765ebad12ef95b0b9836db45cead460bb2142d7799091  t15_400000.csv
    e4beb30e19d5fb8cb9900389e48b2adbeb8b7a0b9284ef52cdb69b10b6b9ae9f  t15_600000.csv

## From census records to task inputs (`design.py`, `make_inputs.py 20151239`)

- Population: the 75,054 block faces (`block_id`) whose earliest 2015-census
  record (`created_at`) is dated 2015-12-31 or earlier, with all 509,530 of
  their tree records. A block face takes the most frequent `nta` of its trees;
  the borough is read from the first two letters of that code.
- `trees_2005`: each 2005 record with valid state-plane coordinates
  (`x_sp` > 900000, `y_sp` > 100000; 95.9% of records) is attached to the
  nearest 2015 tree point (`x_sp`, `y_sp`, feet); if that point is within
  150 ft the record counts for its block face.
- Tree columns: `status` as published; `dbh_in` is `tree_dbh`, or `stump_diam`
  for stumps; `species` is `spc_latin`; `condition` is `health`.
- Sample: drawn with numpy `default_rng(20151239)` as `environment/data/PROTOCOL.md`
  describes, except for the departures below.

Five things were done to the sample that the solver is not told. They are
the hidden part of the task and are recorded in `defects.json`.

0. Stage-1 size measure. Neighbourhoods were drawn by the protocol's
   systematic size-proportional rule with the number of block faces as the
   size, not the sum of `trees_2005` that the protocol names. This stands for
   a selection script reading the wrong size column. The draw is otherwise
   exactly as written, so replaying it identifies the measure.
1. Block-face selection. In 32 of the 108 selected neighbourhoods (30%, drawn
   at random) the 60 block faces were drawn without replacement with
   probability proportional to 1 / (trees_2005 + 3) instead of with equal
   probability. This stands for field offices choosing short, sparsely planted
   block faces. Departures of field staff from a random selection rule are
   documented in survey practice (Ngongo et al., PLoS ONE 2015,
   doi:10.1371/journal.pone.0118025).
2. Completion. An assigned block face is kept as completed with probability
   0.97 - 0.03 x min(trees_2005, 20), multiplied by 0.92 in Manhattan. Records
   of the other assigned block faces are withheld. Nonrandom nonresponse of
   inventory plots is a standing problem in forest inventory (Patterson et
   al. 2012, USDA Forest Service).
3. Diameter unit. In 6 selected neighbourhoods (drawn at random) `dbh_in`
   holds the trunk circumference, floor(diameter x pi + 0.5), for every record.
   This is the unit the crews of this census actually read from their tapes:
   the dataset's data dictionary states that users measured circumference with
   standard tapes and that the value was divided by 3.14159 afterwards. The
   six neighbourhoods are given the reading before that conversion. No other
   measured value was altered.

4. Repeat uploads. The records of 435 completed block faces (8%, drawn at
   random) appear twice; the copies are identical apart from `tree_id`, which
   runs from 800001 in file order. This stands for a submission sent twice
   from a handheld device.

- Rating subsample: `condition` is kept for every live tree whose true
  diameter is 18 to 60 in and for every fifth other live tree (systematic,
  random start), and blanked for the rest.
- Census values (`tests/census_values.csv`): the eight quantities counted over
  all 509,530 records of the population with the published diameters
  (`design.census_values`).

## Choice of the shipped sample (`select_seed.py`, `select_seed.log`)

One interval either contains the census value or not, and on an unlucky sample
a correct analysis with an interval of honest width misses. A first version of
this task shipped the first seed tried; three independent correct analyses
then failed only because that sample was 2.3 to 2.9 sampling SDs low on mean
diameter. To keep that luck out of the grading, seeds are tried in order from
20151231 and the first is kept on which both correct analyses
(`solution/analyze.py` and `authoring/evidence/second_analysis.py`) are within
one sampling SD of the census value on all eight quantities. Seed 20151239,
the ninth tried, is the first. No other property of a candidate sample was
looked at; in particular the incomplete analyses and controls were run only
after the seed was fixed. Seeds 1000 to 1239 were used for the replicate study.
