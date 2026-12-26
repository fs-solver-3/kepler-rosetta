"""Turn the run summaries in runs/ into the tables quoted in README.md.

Usage: python3 summarise.py > summary.md

The full tables repeat the figures of the run files digit for digit (coverage as a
percentage). Where a figure is shortened, it is rounded half up on its decimal text.
"""
import os
import re
from decimal import ROUND_HALF_UP, Decimal

HERE = os.path.dirname(os.path.abspath(__file__))
Q = ["live_trees", "dead_and_stumps", "mean_dbh_in", "large_trees", "poor_condition_pct", "planetree_live", "manhattan_live", "oak_pct"]


def read(label, set_name):
    path = os.path.join(HERE, "runs", f"{label}_{set_name}.txt")
    if not os.path.exists(path):
        return None
    rows, failed = {}, []
    for line in open(path, encoding="utf-8"):
        parts = line.split()
        if parts and parts[0] in Q:
            rows[parts[0]] = [Decimal(x) for x in parts[1:5]]
            failed += [f"{parts[0]}_{k}" for k in parts[5:]]
    m = re.search(r"seasons (\d+), without a valid file (\d+)", open(path, encoding="utf-8").read())
    return rows, failed, int(m.group(1)), int(m.group(2))


def full_table(label, set_name, title):
    got = read(label, set_name)
    if got is None:
        return ""
    rows, failed, n, missing = got
    out = [f"{title} ({n} seasons, {32 - len(failed)} of 32 checks met):", "",
           "| quantity | mean error, % | root mean square error, % | coverage, % | mean half-width, % |", "| --- | --- | --- | --- | --- |"]
    for q in Q:
        r = rows[q]
        out.append(f"| `{q}` | {r[0]:+} | {r[1]} | {(100 * r[2]).normalize():.2f} | {r[3]} |")
    return "\n".join(out) + "\n"


def rounded(value, places):
    return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def short(kind):
    return kind.replace("_mean_error", " bias").replace("_rms_error", " error").replace("_coverage", " coverage").replace("_half_width", " width")


def one_line(label, set_name, name):
    got = read(label, set_name)
    if got is None:
        return f"| {name} | not run | |"
    rows, failed, n, missing = got
    worst_bias = max(Q, key=lambda q: abs(rows[q][0]))
    low_cov = min(Q, key=lambda q: rows[q][2])
    grouped = {}
    for f in failed:
        for k in ("_mean_error", "_rms_error", "_coverage", "_half_width"):
            if f.endswith(k):
                grouped.setdefault(k[1:].replace("_", " "), []).append(f[: -len(k)])
    detail = "; ".join(f"{k}: {', '.join(v)}" for k, v in grouped.items()) or "none"
    return (f"| {name} | {len(failed)} | `{worst_bias}` {rounded(rows[worst_bias][0], 1):+}% mean error, lowest coverage {rounded(100 * rows[low_cov][2], 0)}% (`{low_cov}`) | {detail} |")


print(full_table("reference", "held_out", "Reference on the held-out seasons"))
print(full_table("second", "held_out", "Second analysis on the held-out seasons"))
print(full_table("reference", "calibration", "Reference on the calibration seasons"))
print(full_table("second", "calibration", "Second analysis on the calibration seasons"))
print("Controls on the held-out seasons:\n\n| control | checks failed | largest mean error and lowest coverage | checks failed, by measure |\n| --- | --- | --- | --- |")
for label, name in (("control_shortcut", "shortcut"), ("control_near-copy", "near-copy"), ("control_perturbed", "perturbed"), ("control_published-answer", "published-answer")):
    print(one_line(label, "held_out", name))
print("\nThe reference with one step left out, on the calibration seasons:\n\n| analysis | checks failed | largest mean error and lowest coverage | checks failed, by measure |\n| --- | --- | --- | --- |")
for label, name in (("variant_no_session_weighting", "no lost-session weighting"), ("variant_passed_over_as_lost", "every not-completed block face taken as a lost session"),
                    ("variant_units_as_entered", "diameters as entered"), ("variant_repeat_uploads_kept", "repeat uploads kept"),
                    ("variant_size_measure_as_written", "stage-1 size measure as written"), ("variant_rating_step_five", "rating step fixed at five"),
                    ("variant_drawn_at_random_assumed", "block faces taken as drawn at random"),
                    ("variant_weights_taken_as_known", "jackknife with the final weights taken as known"),
                    ("variant_intervals_15_percent_narrower", "intervals 15% narrower"), ("variant_intervals_30_percent_narrower", "intervals 30% narrower")):
    print(one_line(label, "calibration", name))
