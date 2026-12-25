"""Grade /app/assigned_values.csv against the sealed true values.

Three independent checks, one test each:
  test_coverage         number of intervals that contain the true value
  test_interval_score   mean 90% interval score on the natural-log scale
  test_rms_log_error    RMS of ln(value / true value)

A missing or malformed submission fails all three (reward 0). A missing or
malformed answer key, or a storage error while reading the submission, stops
pytest with return code 3 so that no reward is written.
"""
import csv
import hashlib
import io
import math
import re
import stat
from pathlib import Path

import pytest

SUBMISSION = Path("/app/assigned_values.csv")
TRUTH = Path("/tests/truth.csv")

# Required measurands, fixed independently of the answer key.
EXPECTED_COUNT = 1032
EXPECTED_ID_SHA256 = "f27117eef5cfc383d752c40ed0dd69376aa69ea5f7ea344afc2d7b6d9f6bca05"

HEADER = ["measurand_id", "value_mg_per_kg", "lower_mg_per_kg", "upper_mg_per_kg"]
MAX_BYTES = 1_000_000
NUMBER = re.compile(r"[0-9]+(\.[0-9]*)?([eE][+-]?[0-9]+)?|\.[0-9]+([eE][+-]?[0-9]+)?")
ID = re.compile(r"M[0-9]{4}")

# Hidden limits. See verification_explanation in task.toml and
# authoring/evidence/method_study.log for how they were set.
MIN_COVERED = 826          # of 1032 intervals (80 percent, rounded up)
MAX_INTERVAL_SCORE = 0.023
MAX_RMS_LOG_ERROR = 0.0054


def _load_truth():
    try:
        with open(TRUTH, newline="", encoding="utf-8") as fh:
            rows = list(csv.reader(fh))
    except (OSError, ValueError, csv.Error):
        pytest.exit("Invalid verifier data: cannot read answer key", returncode=3)
    if not rows or rows[0] != ["measurand_id", "round", "true_value_mg_per_kg"]:
        pytest.exit("Invalid verifier data: answer key header", returncode=3)
    truth = {}
    for row in rows[1:]:
        if len(row) != 3 or not ID.fullmatch(row[0]) or row[0] in truth:
            pytest.exit("Invalid verifier data: answer key record", returncode=3)
        try:
            value = float(row[2])
        except ValueError:
            pytest.exit("Invalid verifier data: answer key value", returncode=3)
        if not math.isfinite(value) or value <= 0:
            pytest.exit("Invalid verifier data: answer key value", returncode=3)
        truth[row[0]] = value
    digest = hashlib.sha256("\n".join(sorted(truth)).encode()).hexdigest()
    if len(truth) != EXPECTED_COUNT or digest != EXPECTED_ID_SHA256:
        pytest.exit("Invalid verifier data: required measurands", returncode=3)
    return truth


def _number(text):
    if len(text) > 40 or not NUMBER.fullmatch(text):
        return None
    value = float(text)
    if not math.isfinite(value) or value <= 0:
        return None
    return value


def _load_submission(truth):
    """Return {id: (value, lower, upper)} or None for an unusable submission."""
    try:
        if SUBMISSION.parent.is_symlink():
            return None
        info = SUBMISSION.lstat()
    except FileNotFoundError:
        return None
    except OSError:
        pytest.exit("Cannot inspect submission", returncode=3)
    if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
        return None
    try:
        raw = SUBMISSION.read_bytes()
    except OSError:
        pytest.exit("Read failed", returncode=3)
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
    out = {}
    for row in rows[1:]:
        if len(row) != 4 or row[0] not in truth or row[0] in out:
            return None
        value, lower, upper = (_number(cell) for cell in row[1:])
        if value is None or lower is None or upper is None:
            return None
        if not lower <= value <= upper:
            return None
        out[row[0]] = (value, lower, upper)
    if len(out) != len(truth):
        return None
    return out


@pytest.fixture(scope="module")
def truth():
    return _load_truth()


@pytest.fixture(scope="module")
def submission(truth):
    return _load_submission(truth)


def test_coverage(submission, truth):
    assert submission is not None, "missing or malformed /app/assigned_values.csv"
    covered = sum(1 for key, true in truth.items()
                  if submission[key][1] <= true <= submission[key][2])
    assert covered >= MIN_COVERED, f"{covered} of {len(truth)} intervals cover"


def test_interval_score(submission, truth):
    assert submission is not None, "missing or malformed /app/assigned_values.csv"
    total = 0.0
    for key, true in truth.items():
        _, lower, upper = submission[key]
        t, lo, hi = math.log(true), math.log(lower), math.log(upper)
        total += (hi - lo) + 20.0 * max(lo - t, 0.0) + 20.0 * max(t - hi, 0.0)
    score = total / len(truth)
    assert math.isfinite(score), "interval score is not finite"
    assert score <= MAX_INTERVAL_SCORE, f"mean interval score {score:.5f}"


def test_rms_log_error(submission, truth):
    assert submission is not None, "missing or malformed /app/assigned_values.csv"
    total = 0.0
    for key, true in truth.items():
        total += (math.log(submission[key][0]) - math.log(true)) ** 2
    rms = math.sqrt(total / len(truth))
    assert math.isfinite(rms), "RMS log error is not finite"
    assert rms <= MAX_RMS_LOG_ERROR, f"RMS log error {rms:.5f}"
