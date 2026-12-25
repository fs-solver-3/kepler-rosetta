Near-copy control (must fail).

Method: identical to the reference analysis (log-scale model with a calibration offset per laboratory and segment, a drift per laboratory, change-point search, batches linked across rounds, anchoring on the 48 reference values, rejection of gross errors, intervals from the weighted least-squares covariance) except that the measurement method is not in the model. Each laboratory's calibration as fixed by the reference materials is applied unchanged to the naturally incurred materials.

Data: `/app/data/results.csv`, `/app/data/materials.csv` and `/app/data/reference_values.csv`. `/app/data/labs.csv` is not used.

Limitations: if solvent extraction recovers spiked analyte differently from naturally incurred analyte, every assigned value is biased by the share of extraction laboratories times that difference, and the leave-out checks on the reference materials cannot show it.
