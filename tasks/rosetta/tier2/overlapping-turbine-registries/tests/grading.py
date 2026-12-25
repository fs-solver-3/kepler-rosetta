"""Reading and checking of /app/estimates.csv against the sealed population values.

Kept apart from test_outputs.py so the same code can be run on files at other
paths (authoring/evidence/local_validate.py).

The population values are the true counts of the fixed target population; they do
not depend on which turbines were captured. One estimate check and one interval
check per quantity, all in exact rational arithmetic on the decimal text.
"""
import csv
import io
import math
import re
import stat
from fractions import Fraction
from pathlib import Path

QUANTITIES = (
    "total",
    "texas",
    "california",
    "legacy",
    "modern",
    "iowa",
    "big_project",
)
HEADER = ["quantity", "estimate", "ci_low", "ci_high"]
MAX_BYTES = 10_000
NUMBER = re.compile(r"[+-]?([0-9]+(\.[0-9]*)?|\.[0-9]+)")

# Hidden limits, all relative to the population value of the quantity.
# SAMPLING_SD: relative sampling standard deviation of the reference estimator
# over the replicate study (authoring/evidence/summary.txt), as decimal text.
# An estimate is accepted when |estimate - population| <= ERROR_SDS x SD x population.
# An interval is accepted when it contains the population value and
# NARROW_SDS x SD x population <= (ci_high - ci_low) / 2 <= WIDE_SDS x SD x population.
# All limits inclusive; comparisons in exact rational arithmetic on the decimal text.
# PROVISIONAL values below are replaced from the 400-seed calibration before release.
SAMPLING_SD = {
    "total": "0.0061",
    "texas": "0.0068",
    "california": "0.0319",
    "legacy": "0.0390",
    "modern": "0.0021",
    "iowa": "0.0117",
    "big_project": "0.0101",
}
ERROR_SDS = Fraction(5, 2)
NARROW_SDS = Fraction(1)
WIDE_SDS = Fraction(8)
MAX_REL_ERROR = {name: ERROR_SDS * Fraction(sd) for name, sd in SAMPLING_SD.items()}
HALF_WIDTH = {name: (NARROW_SDS * Fraction(sd), WIDE_SDS * Fraction(sd))
              for name, sd in SAMPLING_SD.items()}


class VerifierDataError(Exception):
    """The sealed population values are missing or malformed."""


class StorageError(Exception):
    """The submission exists but could not be inspected or read."""


def load_population(path):
    try:
        with open(path, newline="", encoding="utf-8") as fh:
            rows = list(csv.reader(fh))
    except (OSError, ValueError, csv.Error) as exc:
        raise VerifierDataError("cannot read population values") from exc
    if not rows or rows[0] != ["quantity", "population_value"]:
        raise VerifierDataError("population values header")
    pop = {}
    for row in rows[1:]:
        if len(row) != 2 or row[0] in pop:
            raise VerifierDataError("population values record")
        if len(row[1]) > 40 or not NUMBER.fullmatch(row[1]):
            raise VerifierDataError("population value")
        value = Fraction(row[1])
        if not math.isfinite(float(value)) or value <= 0:
            raise VerifierDataError("population value")
        pop[row[0]] = value
    # The required quantities are fixed above, independently of the key.
    if sorted(pop) != sorted(QUANTITIES):
        raise VerifierDataError("population values do not match the required quantities")
    for name in QUANTITIES:
        low, high = HALF_WIDTH[name]
        if not (0 < MAX_REL_ERROR[name] < 1 and 0 < low < high < 1):
            raise VerifierDataError("limits")
    return pop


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
            seen[row[0]] = None  # a repeated quantity is invalid; the others still count
            continue
        values = tuple(_number(cell) for cell in row[1:])
        ok = None not in values and values[1] <= values[0] <= values[2]
        seen[row[0]] = values if ok else None
    return {name: seen.get(name) for name in QUANTITIES}


def estimate_ok(name, submission, population):
    """|estimate - population| <= limit x population, exactly."""
    if submission is None or submission[name] is None:
        return False, "no usable row"
    miss = abs(submission[name][0] - population[name])
    ok = miss <= MAX_REL_ERROR[name] * population[name]
    return ok, f"relative error {float(miss / population[name]):.6f}"


def interval_ok(name, submission, population):
    """Interval contains the population value and its half-width is in range, exactly."""
    if submission is None or submission[name] is None:
        return False, "no usable row"
    _, low, high = submission[name]
    half = (high - low) / 2
    covers = low <= population[name] <= high
    narrowest, widest = HALF_WIDTH[name]
    in_range = narrowest * population[name] <= half <= widest * population[name]
    return covers and in_range, f"covers {covers}, relative half-width {float(half / population[name]):.6f}"
