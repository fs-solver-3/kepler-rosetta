Shortcut control (must fail).

Method: each measurand is treated separately. The assigned value is the median of the reported laboratory means on the log scale; the 90% interval is the median plus or minus 1.645 x 1.2533 x scaled MAD / sqrt(number of laboratories).

Data: `/app/data/results.csv` only. The reference values, the round structure and the reported standard deviations are not used.

Limitations: this estimates what the laboratories agree on, not the true mass fraction. Calibration errors shared by a laboratory's results are neither estimated nor removed, so the values inherit the average calibration error of whichever laboratories reported.
