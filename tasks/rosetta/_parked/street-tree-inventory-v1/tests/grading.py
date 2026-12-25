"""Reading and checking of /app/estimates.csv against the sealed census values.

Kept apart from test_outputs.py so that the same code can be exercised on
files at other paths (authoring/evidence/local_validate.py).
"""
import csv
import io
import math
import re
import stat
from fractions import Fraction
from pathlib import Path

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
HEADER = ["quantity", "estimate", "ci_low", "ci_high"]
MAX_BYTES = 10_000
NUMBER = re.compile(r"[+-]?([0-9]+(\.[0-9]*)?|\.[0-9]+)")

# Hidden limits, all relative to the census value of the quantity.
# SAMPLING_SD: relative sampling SD of the reference estimator over 240
# replicate samples (authoring/evidence/summary.txt), as decimal text.
# An estimate is accepted when |estimate - census| <= ERROR_SDS x SD x census.
# An interval is accepted when it contains the census value and
# NARROW_SDS x SD x census <= (ci_high - ci_low) / 2 <= WIDE_SDS x SD x census.
# All limits are inclusive. Comparisons are made in exact rational arithmetic
# on the decimal text of the submission, the census values and the limits, so
# a value exactly on a limit is accepted and the next decimal beyond it is not.
SAMPLING_SD = {
    "live_trees": "0.021",
    "dead_and_stumps": "0.0501",
    "mean_dbh_in": "0.0144",
    "large_trees": "0.0702",
    "poor_condition_pct": "0.0736",
    "planetree_live": "0.0587",
    "manhattan_live": "0.0551",
    "oak_pct": "0.0496",
}
ERROR_SDS = Fraction(5, 2)
NARROW_SDS = Fraction(1)
WIDE_SDS = Fraction(8)
MAX_REL_ERROR = {name: ERROR_SDS * Fraction(sd) for name, sd in SAMPLING_SD.items()}
HALF_WIDTH = {name: (NARROW_SDS * Fraction(sd), WIDE_SDS * Fraction(sd)) for name, sd in SAMPLING_SD.items()}


class VerifierDataError(Exception):
    """The sealed census values are missing or malformed."""


class StorageError(Exception):
    """The submission exists but could not be inspected or read."""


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
        low, high = HALF_WIDTH[name]
        if not (0 < MAX_REL_ERROR[name] < 1 and 0 < low < high < 1):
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


def load_submission(path):
    """Return {quantity: (estimate, ci_low, ci_high) or None}, or None.

    None for the whole file means it is missing or not the required table.
    None for one quantity means its row is missing, repeated or not numeric.
    """
    path = Path(path)
    try:
        if path.parent.is_symlink():
            return None
        info = path.lstat()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise StorageError("cannot inspect submission") from exc
    if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
        return None
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise StorageError("read failed") from exc
    if len(raw) > MAX_BYTES:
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


def estimate_ok(name, submission, census):
    """|estimate - census| <= limit x census, exactly."""
    if submission is None or submission[name] is None:
        return False, "no usable row"
    miss = abs(submission[name][0] - census[name])
    ok = miss <= MAX_REL_ERROR[name] * census[name]
    return ok, f"relative error {float(miss / census[name]):.6f}"


def interval_ok(name, submission, census):
    """Interval contains the census value and its half-width is in range, exactly."""
    if submission is None or submission[name] is None:
        return False, "no usable row"
    _, low, high = submission[name]
    half = (high - low) / 2
    covers = low <= census[name] <= high
    narrowest, widest = HALF_WIDTH[name]
    in_range = narrowest * census[name] <= half <= widest * census[name]
    return covers and in_range, f"covers {covers}, relative half-width {float(half / census[name]):.6f}"
