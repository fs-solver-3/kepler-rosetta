# Hints for reviewers

1. `PROTOCOL.md` lists eight kinds of departure. The example season has three of them (1, 4 and 5); a
   held-out season can have any mix, so each kind has to be detected from the season's own files.
2. The record identifier ends in the handheld's running number, given when a record is opened. Numbers
   missing between two completed block faces of an office are records opened in sessions that were lost.
   A not-completed block face that used no number was passed over, not lost.
3. A session is lost while a record is being saved, so a block face with y records is completed with
   probability (1 - q)^y. Adjusting for missing block faces by the 2005 count alone leaves the counts
   several percent low; completed block faces need the weight (1 - q)^-y, with q = lost sessions divided
   by records opened.
4. The circumference and centimetre entries of a neighbourhood all lie on the lattice of round(pi k) or
   round(2.54 k), and only under the right unit is every live tree of 18 to 60 in rated.
5. The stage-1 draw has one random start per borough; replaying it under each size measure shows which
   one was used.
6. The intervals decide most outcomes. The loss rate, the selection adjustment and the calibration are
   estimated from the same season, and the population varies far more between neighbourhoods than a
   population rebuilt from one season's completed block faces does. Treating imputed block faces
   as observed, or tuning the width on such a rebuilt population, gives intervals that are too narrow;
   reusing the final weights in every replicate, without the calibration, gives intervals that are too wide.
   Repeating every data-dependent step in a jackknife or bootstrap over neighbourhoods gives honest ones.
