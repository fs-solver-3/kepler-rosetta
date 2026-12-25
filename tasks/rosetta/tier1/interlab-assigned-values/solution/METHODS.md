Assigned values for the ring-trial measurands: methods

Data used. All 10,572 rows of `/app/data/results.csv` (14 laboratories, 30 rounds, 1,080 measurands), the batch of every measurand from `/app/data/materials.csv` (839 batches; 431 measurands belong to a batch that was sent more than once), the method of every laboratory from `/app/data/labs.csv` (8 SE, 6 TD) and the 48 reference values. Values are analysed as natural logarithms because a calibration error is multiplicative. Nothing was removed beforehand; results were set aside inside the fit as described below.

Model. For the result of laboratory j on a material of batch b in round r: ln(mean) = theta_b + offset_(j, segment) + rate_j x (rounds since the segment began) - kappa x [j uses SE and the material is naturally incurred] + error. theta_b is the log true value of the batch, shared by all its test materials and fixed to the reference value for the 48 reference batches. A segment is a run of rounds between two replacements of a laboratory's calibration stock. kappa is a deficit in what solvent extraction recovers from naturally incurred material relative to spiked material. The error variance is tau^2 + sigma_j^2 / n, with sigma_j the laboratory's repeatability RSD and tau the laboratory-by-material standard deviation.

Why kappa is in the model and attributed to SE. The reference materials are spiked, the others are naturally incurred, and the two methods need not treat the two forms alike. The data identify only the change in the SE-minus-TD difference between spiked and incurred materials. Total dissolution measures all of the analyte whatever its form, so TD is taken as unbiased by form and the change is assigned to SE.

Estimation.
1. Repeatability: the reported relative variances were pooled into one sigma_j per laboratory (single reported SDs rest on 1 to 5 degrees of freedom).
2. Fit: theta, offsets, rates and kappa by weighted least squares with theta eliminated analytically. The reference batches fix the offsets and rates on the true scale; batches sent in more than one round tie later rounds to earlier ones.
3. Gross errors: a result was set aside when its bias-corrected log value lay more than 4 standard deviations from the median for its batch (from the reference value for reference batches); results more than a factor e from the batch median were set aside from the start. Result: 214 of 10,572 results (2.0%), 29 of them off by about a factor of ten.
4. Stock replacements: starting from one segment per laboratory, the split with the largest two-sample score statistic on a laboratory's residuals was accepted while the statistic exceeded 25, refitting after each split. Result: 16 change points in 10 laboratories.
5. tau from the median squared standardised residual. Result: tau = 1.0%.

Intervals. Var(theta_b) = 1 / (sum of weights) + a_b' Cov(offsets, rates, kappa) a_b, where a_b holds the weights with which those parameters enter the batch. The interval is exp(theta_b -/+ 1.645 se). The median half-width is 0.69%.

What the analysis supports.
- SE laboratories read naturally incurred materials low relative to spiked ones: kappa = 2.78% with standard error 0.14%.
- Calibration stocks drift: all 14 fitted rates are negative, from -0.04% to -0.27% per round, mean -0.15% per round. The common part of this drift is identified by the repeated batches, not by the laboratories alone.
- Laboratory offsets change abruptly: 16 accepted splits, each with a score statistic above 25.
- The reported SDs understate the scatter of a result: tau = 1.0% in addition to repeatability.
- Leaving any of the first three out changes the assigned values by more than the interval half-width (kappa: about 1.7% on average; drift: about 1%).

Speculation, not tested. That TD is free of a form effect rests on the description of the method, not on these data; if TD also under-recovered incurred analyte, all values here would be low by that amount. The abrupt changes are interpreted as new stocks because that is how the laboratories are said to work.

Limitations.
- kappa is taken as one value for all SE laboratories and all materials. Laboratory-to-laboratory differences in recovery are absorbed by offsets only in segments without reference materials.
- Drift is taken as linear with one rate per laboratory for all its stocks.
- After round 6 the true scale is carried by repeated batches and by laboratories between detected changes; undetected changes smaller than about 0.5% remain in the residual variance.
- The change-point search is greedy, and a change is located only to within the rounds in which the laboratory took part.
- Intervals use a normal quantile and treat sigma_j, tau and the segmentation as known, so they are slightly optimistic for batches reported by few laboratories.
