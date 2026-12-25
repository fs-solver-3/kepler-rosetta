"""Seeds of every season drawn for this task.

EXAMPLE_SEED    the season shipped to the solver in environment/data/season_a
CALIBRATION     200 seasons used only to set the hidden limits (authoring/evidence)
HELD_OUT        800 seasons the verifier grades on (tests/season_digests.csv)
The three sets do not overlap. No seed was chosen by looking at results.
"""
EXAMPLE_SEED = 20151231
CALIBRATION = list(range(20150001, 20150201))
HELD_OUT = list(range(20160001, 20160801))
