"""Grade /app/estimates.csv: one estimate check and one interval check per quantity.

A missing or malformed submission fails the affected checks (reward 0). Missing or
malformed population values, or a storage error while reading the submission, stop
pytest with return code 3 so that no reward is written.
"""
import sys

import pytest

sys.path.insert(0, "/tests")
import grading  # noqa: E402

SUBMISSION = "/app/estimates.csv"
POPULATION = "/tests/population_values.csv"


@pytest.fixture(scope="module")
def population():
    try:
        return grading.load_population(POPULATION)
    except grading.VerifierDataError as exc:
        pytest.exit(f"Invalid verifier data: {exc}", returncode=3)


@pytest.fixture(scope="module")
def submission(population):
    try:
        return grading.load_submission(SUBMISSION)
    except grading.StorageError as exc:
        pytest.exit(f"Read failed: {exc}", returncode=3)


def _estimate(name, submission, population):
    ok, detail = grading.estimate_ok(name, submission, population)
    assert ok, f"{name}: {detail}"


def _interval(name, submission, population):
    ok, detail = grading.interval_ok(name, submission, population)
    assert ok, f"{name}: {detail}"


def test_total_estimate(submission, population):
    _estimate("total", submission, population)


def test_total_interval(submission, population):
    _interval("total", submission, population)


def test_texas_estimate(submission, population):
    _estimate("texas", submission, population)


def test_texas_interval(submission, population):
    _interval("texas", submission, population)


def test_california_estimate(submission, population):
    _estimate("california", submission, population)


def test_california_interval(submission, population):
    _interval("california", submission, population)


def test_legacy_estimate(submission, population):
    _estimate("legacy", submission, population)


def test_legacy_interval(submission, population):
    _interval("legacy", submission, population)


def test_modern_estimate(submission, population):
    _estimate("modern", submission, population)


def test_modern_interval(submission, population):
    _interval("modern", submission, population)


def test_iowa_estimate(submission, population):
    _estimate("iowa", submission, population)


def test_iowa_interval(submission, population):
    _interval("iowa", submission, population)


def test_big_project_estimate(submission, population):
    _estimate("big_project", submission, population)


def test_big_project_interval(submission, population):
    _interval("big_project", submission, population)
