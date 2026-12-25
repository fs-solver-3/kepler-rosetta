Your workspace is the current directory. Wherever the task refers to an absolute path under /app, use the corresponding path under ./app instead (so /app/data/numbers.csv is ./app/data/numbers.csv, and write outputs to ./app/partition.json and ./app/METHODS.md). Use only files inside the current directory; do not access the internet. Python 3 with numpy, scipy and pandas is available as python3; do not install packages. Nobody will answer questions. Finish by writing the required files.

You are given a multiset of positive integers and must split it into two groups so that the two group sums are as close as possible. This is the number-partitioning problem. For a labelling that assigns each value to group 0 or group 1, the discrepancy is the absolute difference between the sum of the values in group 0 and the sum of the values in group 1. Find a labelling whose discrepancy is as small as possible, and report that smallest discrepancy together with a labelling that achieves it.

The values are at `/app/data/numbers.csv`, a comma-free file with a header line `value` followed by one integer per line, in file order. Every value is a positive integer and must be treated as exact: the values are far larger than can be held exactly in double-precision floating point, so use exact integer arithmetic throughout. There are no repeated rows merged for you; label every row, including equal values, independently.

Write your result to `/app/partition.json` as a single JSON object with exactly these two keys:

- `group`: a JSON array of integers with one entry per input row, in the same order as the rows of `/app/data/numbers.csv`. Each entry is `0` or `1`, giving the group that value is assigned to.
- `discrepancy`: a single nonnegative integer, the absolute difference between the two group sums produced by your `group` labelling.

Your reported `discrepancy` is compared with the true minimum discrepancy of this instance. The `group` labelling must be valid, with exactly one label in `{0, 1}` for every input row in order, and the discrepancy computed from it must equal the `discrepancy` you report. Encode `discrepancy` as a JSON integer literal (JSON cannot hold an integer this large as anything else); do not use floating-point or scientific notation.

Also write `/app/METHODS.md` describing how you arrived at the result: the method you used, any bounds or optimality argument supporting the discrepancy you report, the assumptions or approximations you made, and the limitations of your result. Keep clearly separate anything that is speculative rather than supported. The contents of `/app/METHODS.md` are not scored; an identical `/app/partition.json` earns the same result with or without it.

You have 28800 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
