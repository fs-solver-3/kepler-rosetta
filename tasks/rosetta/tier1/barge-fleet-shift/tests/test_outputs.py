"""Checks of /app/forecast.json: eighteen long-run rates, each compared with its reference rate.

A fault in the verifier's own files, or a storage error, ends the session with an exit code above 1 and leaves no reward.
A missing, unreadable or incomplete forecast fails the checks. TASK_APP moves the workspace for runs outside the container.
"""
import json
import math
import os
import stat
from pathlib import Path

import pytest

FORECAST = Path(os.environ.get("TASK_APP", "/app"), "forecast.json")
LARGEST_FILE = 1_000_000  # bytes, stated in the instruction
NAMES = """case_01 case_02 case_03 case_04 case_05 case_06 case_07 case_08 case_09
           case_10 case_11 case_12 case_13 case_14 case_15 case_16 case_17 case_18""".split()


def reference():
    here = Path(__file__).resolve().parent
    try:
        rate = json.loads((here / "reference_rates.json").read_text(encoding="utf-8"))
        limit = json.loads((here / "limits.json").read_text(encoding="utf-8"))["relative_error"]
        sound = (sorted(rate) == NAMES and all(type(v) is float and math.isfinite(v) and v > 0 for v in rate.values())
                 and type(limit) is float and 0 < limit < 1)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        sound = False
    if not sound:
        pytest.exit("The verifier's own reference files are damaged", returncode=3)
    return rate, limit


RATE, LIMIT = reference()


def whole(digits):
    try:
        return int(digits)
    except ValueError:  # more digits than Python converts
        return None


def once(pairs):
    """A name given twice has no usable value."""
    seen = {}
    for name, value in pairs:
        seen[name] = None if name in seen else value
    return seen


@pytest.fixture(scope="module")
def forecast():
    try:
        if FORECAST.parent.is_symlink() or not stat.S_ISREG(FORECAST.lstat().st_mode):
            return {}
        with open(FORECAST, "rb") as f:
            raw = f.read(LARGEST_FILE + 1)
    except (FileNotFoundError, NotADirectoryError):
        return {}
    except OSError as fault:
        pytest.exit(f"The forecast could not be read: {fault}", returncode=3)
    if len(raw) > LARGEST_FILE:
        return {}
    try:
        table = json.loads(raw.decode("utf-8-sig"), parse_int=whole, object_pairs_hook=once)
    except (ValueError, RecursionError):
        return {}
    return table if isinstance(table, dict) else {}


def agrees(forecast, name):
    value = forecast.get(name)
    assert type(value) in (int, float), f"{name}: no number"
    try:
        value = float(value)
    except OverflowError:
        value = math.inf
    assert math.isfinite(value) and value > 0, f"{name}: not a positive finite number"
    assert abs(value - RATE[name]) <= LIMIT * RATE[name], f"{name}: {value} loads per week does not agree with the reference rate"


def test_site_a_with_4_barges(forecast):
    agrees(forecast, "case_01")


def test_site_a_with_5_barges(forecast):
    agrees(forecast, "case_02")


def test_site_a_with_6_barges(forecast):
    agrees(forecast, "case_03")


def test_site_b_with_7_barges(forecast):
    agrees(forecast, "case_04")


def test_site_b_with_8_barges(forecast):
    agrees(forecast, "case_05")


def test_site_b_with_9_barges(forecast):
    agrees(forecast, "case_06")


def test_site_c_with_2_barges(forecast):
    agrees(forecast, "case_07")


def test_site_c_with_3_barges(forecast):
    agrees(forecast, "case_08")


def test_site_c_with_4_barges(forecast):
    agrees(forecast, "case_09")


def test_site_d_with_2_barges(forecast):
    agrees(forecast, "case_10")


def test_site_d_with_3_barges(forecast):
    agrees(forecast, "case_11")


def test_site_d_with_4_barges(forecast):
    agrees(forecast, "case_12")


def test_site_e_with_7_barges(forecast):
    agrees(forecast, "case_13")


def test_site_e_with_8_barges(forecast):
    agrees(forecast, "case_14")


def test_site_e_with_9_barges(forecast):
    agrees(forecast, "case_15")


def test_site_f_with_9_barges(forecast):
    agrees(forecast, "case_16")


def test_site_f_with_10_barges(forecast):
    agrees(forecast, "case_17")


def test_site_f_with_11_barges(forecast):
    agrees(forecast, "case_18")
