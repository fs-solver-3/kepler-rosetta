"""Grade /app/answer.json for perfect-matching-count.

One scored check: the reported integer count of perfect matchings must equal the
exact permanent of the biadjacency matrix, sealed in /tests/truth.json. The
answer is a single integer, so there is no submitted program to run and no
tolerance: correctness is exact integer equality.
"""
import json
import stat
from pathlib import Path

import pytest

ANSWER = Path("/app/answer.json")
TRUTH = Path("/tests/truth.json")
MAX_BYTES = 100000  # must match the limit stated in instruction.md


def answer_integer(token):
    # JSON integers are parsed through this. An integer beyond Python's digit
    # limit (or otherwise unconvertible) becomes None instead of raising, so an
    # oversized value in any field cannot crash grading or masquerade as a count.
    try:
        return int(token)
    except ValueError:
        return None


def unique_pairs(pairs):
    # Reject a repeated "count" key: keep None if a key appears more than once.
    out = {}
    for key, value in pairs:
        out[key] = None if key in out else value
    return out


def load_truth():
    # Verifier data: load and validate independently of the submission. A broken
    # key stops grading (returncode 3) without writing any reward.
    try:
        raw = TRUTH.read_text()
    except OSError:
        pytest.exit("Cannot read verifier truth", returncode=3)
    try:
        data = json.loads(raw)
    except ValueError:
        pytest.exit("Invalid verifier truth", returncode=3)
    if not isinstance(data, dict) or type(data.get("count")) is not int:
        pytest.exit("Invalid verifier truth", returncode=3)
    return data["count"]


@pytest.fixture(scope="module")
def truth():
    return load_truth()


@pytest.fixture(scope="module")
def observed():
    # Reject non-regular files (e.g. a symlink to a parent dir). A missing file
    # earns zero (None); a storage error stops grading without a reward.
    try:
        if not stat.S_ISREG(ANSWER.lstat().st_mode):
            return None
    except FileNotFoundError:
        return None
    except OSError:
        pytest.exit("Cannot inspect submission", returncode=3)
    try:
        if ANSWER.lstat().st_size > MAX_BYTES:
            return None
    except OSError:
        pytest.exit("Cannot inspect submission", returncode=3)
    try:
        raw = ANSWER.read_bytes()
    except OSError:
        pytest.exit("Cannot read submission", returncode=3)
    try:
        return json.loads(raw, parse_int=answer_integer, object_pairs_hook=unique_pairs)
    except ValueError:
        return None


def test_count(observed, truth):
    assert type(observed) is dict
    assert type(observed.get("count")) is int
    assert observed["count"] == truth
