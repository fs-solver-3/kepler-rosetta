"""Per-measurand consensus: median of the laboratory means, MAD-based 90% interval."""
import csv
import math
import statistics
import sys

results_path, refs_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
with open(refs_path, newline="") as fh:
    refs = {row["measurand_id"] for row in csv.DictReader(fh)}
values = {}
with open(results_path, newline="") as fh:
    for row in csv.DictReader(fh):
        if row["measurand_id"] not in refs:
            values.setdefault(row["measurand_id"], []).append(math.log(float(row["mean_mg_per_kg"])))
with open(out_path, "w", newline="") as fh:
    writer = csv.writer(fh)
    writer.writerow(["measurand_id", "value_mg_per_kg", "lower_mg_per_kg", "upper_mg_per_kg"])
    for key in sorted(values):
        z = values[key]
        med = statistics.median(z)
        mad = 1.4826 * statistics.median(abs(v - med) for v in z)
        half = 1.645 * 1.2533 * mad / math.sqrt(len(z))
        writer.writerow([key, f"{math.exp(med):.6g}", f"{math.exp(med - half):.6g}", f"{math.exp(med + half):.6g}"])
