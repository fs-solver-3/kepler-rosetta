"""Reference analysis, then a common 0.40 percent upward shift of all outputs."""
import math
import sys

import analyze

SHIFT = math.log(1.0040)
data = analyze.load(sys.argv[1])
out = analyze.analyse(data)
analyze.write_output(sys.argv[2], analyze.per_measurand(data, out), shift=SHIFT)
