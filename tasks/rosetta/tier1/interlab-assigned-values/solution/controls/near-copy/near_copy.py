"""Reference analysis without the extraction-method term (use_method=False)."""
import sys

import analyze

data = analyze.load(sys.argv[1])
out = analyze.analyse(data, use_method=False)
analyze.write_output(sys.argv[2], analyze.per_measurand(data, out))
