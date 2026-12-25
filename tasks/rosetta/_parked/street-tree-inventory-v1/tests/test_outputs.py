"""Grade /app/estimates.csv: one estimate check and one interval check per quantity.

A missing or malformed submission fails the affected checks (reward 0). Missing
or malformed census values, or a storage error while reading the submission,
stop pytest with return code 3 so that no reward is written.
"""
import sys

import pytest

sys.path.insert(0, "/tests")
import grading  # noqa: E402

SUBMISSION = "/app/estimates.csv"
CENSUS = "/tests/census_values.csv"


@pytest.fixture(scope="module")
def census():
    try:
        return grading.load_census(CENSUS)
    except grading.VerifierDataError as exc:
        pytest.exit(f"Invalid verifier data: {exc}", returncode=3)


@pytest.fixture(scope="module")
def submission(census):
    try:
        return grading.load_submission(SUBMISSION)
    except grading.StorageError as exc:
        pytest.exit(f"Read failed: {exc}", returncode=3)


def _estimate(name, submission, census):
    ok, detail = grading.estimate_ok(name, submission, census)
    assert ok, f"{name}: {detail}"


def _interval(name, submission, census):
    ok, detail = grading.interval_ok(name, submission, census)
    assert ok, f"{name}: {detail}"


def test_live_trees_estimate(submission, census):
    _estimate("live_trees", submission, census)


def test_live_trees_interval(submission, census):
    _interval("live_trees", submission, census)


def test_dead_and_stumps_estimate(submission, census):
    _estimate("dead_and_stumps", submission, census)


def test_dead_and_stumps_interval(submission, census):
    _interval("dead_and_stumps", submission, census)


def test_mean_dbh_in_estimate(submission, census):
    _estimate("mean_dbh_in", submission, census)


def test_mean_dbh_in_interval(submission, census):
    _interval("mean_dbh_in", submission, census)


def test_large_trees_estimate(submission, census):
    _estimate("large_trees", submission, census)


def test_large_trees_interval(submission, census):
    _interval("large_trees", submission, census)


def test_poor_condition_pct_estimate(submission, census):
    _estimate("poor_condition_pct", submission, census)


def test_poor_condition_pct_interval(submission, census):
    _interval("poor_condition_pct", submission, census)


def test_planetree_live_estimate(submission, census):
    _estimate("planetree_live", submission, census)


def test_planetree_live_interval(submission, census):
    _interval("planetree_live", submission, census)


def test_manhattan_live_estimate(submission, census):
    _estimate("manhattan_live", submission, census)


def test_manhattan_live_interval(submission, census):
    _interval("manhattan_live", submission, census)


def test_oak_pct_estimate(submission, census):
    _estimate("oak_pct", submission, census)


def test_oak_pct_interval(submission, census):
    _interval("oak_pct", submission, census)
