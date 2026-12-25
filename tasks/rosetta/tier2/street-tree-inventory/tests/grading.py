"""Parsing of one season's result file and the four measures per quantity.

Kept apart from test_outputs.py so that the same code grades results gathered
outside the verifier (authoring/evidence).

All limits are inclusive. Every comparison is made in exact rational arithmetic
on the decimal text of the results, the census values and the limits, so a
measure exactly on a limit is accepted and the next decimal beyond it is not.
No square root is taken: the root mean square is compared through its square.
"""
import csv
import io
import math
import re
from fractions import Fraction

QUANTITIES = (
    "live_trees",
    "dead_and_stumps",
    "mean_dbh_in",
    "large_trees",
    "poor_condition_pct",
    "planetree_live",
    "manhattan_live",
    "oak_pct",
)
MEASURES = ("mean_error", "rms_error", "coverage", "half_width")
HEADER = ["quantity", "estimate", "ci_low", "ci_high"]
MAX_BYTES = 10_000          # size limit of one result file
MAX_PROGRAM_BYTES = 200_000  # size limit of the submitted program
NUMBER = re.compile(r"[+-]?([0-9]+(\.[0-9]*)?|\.[0-9]+)")

# Hidden limits, as decimal text. ERROR_UNIT is the root mean square relative
# error of the reference program over the 200 calibration seasons
# (authoring/evidence/runs/reference_calibration.txt); HALF_UNIT is its mean relative half-width.
#   mean_error   |mean relative error|            <= BIAS_UNITS  x ERROR_UNIT
#   rms_error    root mean square relative error  <= RMS_UNITS   x ERROR_UNIT
#   coverage     share of seasons covered         >= MIN_COVERAGE
#   half_width   NARROW_UNITS x ERROR_UNIT <= mean relative half-width <= WIDE_UNITS x HALF_UNIT
ERROR_UNIT = {
    "live_trees": "0.0162",
    "dead_and_stumps": "0.0468",
    "mean_dbh_in": "0.0146",
    "large_trees": "0.0624",
    "poor_condition_pct": "0.1125",
    "planetree_live": "0.0589",
    "manhattan_live": "0.0327",
    "oak_pct": "0.0501",
}
HALF_UNIT = {
    "live_trees": "0.0399",
    "dead_and_stumps": "0.1057",
    "mean_dbh_in": "0.0374",
    "large_trees": "0.1452",
    "poor_condition_pct": "0.2239",
    "planetree_live": "0.1329",
    "manhattan_live": "0.0849",
    "oak_pct": "0.1077",
}
BIAS_UNITS = Fraction("0.5")
RMS_UNITS = Fraction("1.5")
MIN_COVERAGE = Fraction("0.93")
NARROW_UNITS = Fraction("1")
WIDE_UNITS = Fraction("1.5")


class VerifierDataError(Exception):
    """Sealed verifier data are missing or malformed."""


def limits(name):
    unit, half = Fraction(ERROR_UNIT[name]), Fraction(HALF_UNIT[name])
    return {
        "max_abs_mean_error": BIAS_UNITS * unit,
        "max_rms_error": RMS_UNITS * unit,
        "min_coverage": MIN_COVERAGE,
        "min_half_width": NARROW_UNITS * unit,
        "max_half_width": WIDE_UNITS * half,
    }


def load_census(path):
    try:
        with open(path, newline="", encoding="utf-8") as fh:
            rows = list(csv.reader(fh))
    except (OSError, ValueError, csv.Error) as exc:
        raise VerifierDataError("cannot read census values") from exc
    if not rows or rows[0] != ["quantity", "census_value"]:
        raise VerifierDataError("census values header")
    census = {}
    for row in rows[1:]:
        if len(row) != 2 or row[0] in census:
            raise VerifierDataError("census values record")
        if len(row[1]) > 40 or not NUMBER.fullmatch(row[1]):
            raise VerifierDataError("census value")
        value = Fraction(row[1])
        if not math.isfinite(float(value)) or value <= 0:
            raise VerifierDataError("census value")
        census[row[0]] = value
    # The required quantities are fixed above, independently of the key.
    if sorted(census) != sorted(QUANTITIES):
        raise VerifierDataError("census values do not match the required quantities")
    for name in QUANTITIES:
        lim = limits(name)
        if not (0 < lim["max_abs_mean_error"] < lim["max_rms_error"] < 1 and 0 < lim["min_half_width"] < lim["max_half_width"] < 1
                and 0 < lim["min_coverage"] < 1):
            raise VerifierDataError("limits")
    return census


def _number(text):
    """Exact value of a plain decimal of at most 40 characters, or None."""
    if len(text) > 40 or not NUMBER.fullmatch(text):
        return None
    try:
        if not math.isfinite(float(text)):
            return None
    except (ValueError, OverflowError):
        return None
    return Fraction(text)


def parse_result(raw):
    """One season's result file: {quantity: (estimate, ci_low, ci_high) or None}, or None.

    None for the whole file means it is not the required table (too long, not
    UTF-8, wrong header, a row that is not one of the eight quantities). None
    for one quantity means its row is missing, repeated or not three plain
    decimals with ci_low <= estimate <= ci_high.
    """
    if raw is None or len(raw) > MAX_BYTES:
        return None
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None
    csv.field_size_limit(MAX_BYTES)
    try:
        rows = [row for row in csv.reader(io.StringIO(text, newline="")) if row]
    except csv.Error:
        return None
    if not rows or rows[0] != HEADER:
        return None
    seen = {}
    for row in rows[1:]:
        if len(row) != 4 or row[0] not in QUANTITIES:
            return None
        if row[0] in seen:
            seen[row[0]] = None  # a repeated quantity is invalid, the others still count
            continue
        values = tuple(_number(cell) for cell in row[1:])
        ok = None not in values and values[1] <= values[0] <= values[2]
        seen[row[0]] = values if ok else None
    return {name: seen.get(name) for name in QUANTITIES}


def measures(name, results, census):
    """Exact sums over the seasons for one quantity.

    results: one entry per season, each the output of parse_result (or None).
    A season without a usable row for the quantity counts as a relative error
    of 1, an interval that does not contain the census value and a half-width
    of 0.
    """
    truth = census[name]
    n = len(results)
    err = sq = half = Fraction(0)
    covered = usable = 0
    for res in results:
        row = None if res is None else res[name]
        if row is None:
            err += 1
            sq += 1
            continue
        usable += 1
        est, low, high = row
        e = (est - truth) / truth
        err += e
        sq += e * e
        half += (high - low) / (2 * truth)
        covered += int(low <= truth <= high)
    return {"n": n, "usable": usable, "sum_error": err, "sum_square": sq, "covered": covered, "sum_half": half}


def check(name, kind, results, census):
    """(passed, detail) for one of the four measures of one quantity."""
    if not results:
        return False, "no seasons were run"
    m = measures(name, results, census)
    lim = limits(name)
    n = m["n"]
    if kind == "mean_error":
        ok = abs(m["sum_error"]) <= lim["max_abs_mean_error"] * n
        detail = f"mean relative error {float(m['sum_error'] / n):+.6f}"
    elif kind == "rms_error":
        ok = m["sum_square"] <= lim["max_rms_error"] ** 2 * n
        detail = f"root mean square relative error {math.sqrt(float(m['sum_square'] / n)):.6f}"
    elif kind == "coverage":
        ok = m["covered"] >= lim["min_coverage"] * n
        detail = f"covered in {m['covered']} of {n} seasons"
    elif kind == "half_width":
        ok = lim["min_half_width"] * n <= m["sum_half"] <= lim["max_half_width"] * n
        detail = f"mean relative half-width {float(m['sum_half'] / n):.6f}"
    else:
        raise ValueError(kind)
    return ok, f"{name}: {detail} ({m['usable']} of {n} seasons with a usable row)"
