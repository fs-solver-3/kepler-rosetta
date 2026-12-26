"""Feeds good, wrong and broken files to tests/test_outputs.py, and damages the verifier's own files.

    python3 verifier_checks.py

Expected: the reference rates pass; answers just inside the limit pass and just outside fail, on both sides; malformed
submissions fail without an error in the checks; damaged reference files stop the session with an exit code above 1, for which
tests/test.sh writes no reward. The step from the test report to the reward (tests/decide.py) is tried on small reports.
"""
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TESTS = Path(__file__).resolve().parents[2] / "tests"
KEY = json.loads((TESTS / "reference_rates.json").read_text())
LIMIT = json.loads((TESTS / "limits.json").read_text())["relative_error"]
FIRST = "case_01"


def session(body, tests=TESTS, name="forecast.json"):
    """(exit code, failed, passed) of the checks on one submission; body None submits nothing."""
    with tempfile.TemporaryDirectory() as d:
        if body == "folder":
            Path(d, name).mkdir()
        elif body is not None:
            Path(d, name).write_bytes(body if isinstance(body, bytes) else body.encode())
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(tests / "test_outputs.py")], cwd=d,
                           env={**os.environ, "TASK_APP": d, "PYTHONDONTWRITEBYTECODE": "1"}, capture_output=True, text=True)
    count = lambda word: int((re.search(rf"(\d+) {word}", r.stdout) or [0, 0])[1])
    return r.returncode, count("failed"), count("passed"), count("error")


def scaled(factor, only=None):
    return json.dumps({c: v * factor if only in (None, c) else v for c, v in KEY.items()})


def swap(value):
    return json.dumps({**KEY, FIRST: value})


eps = 1e-9
cases = [("reference rates", json.dumps(KEY), 0), ("all at the upper limit, just inside", scaled(1 + LIMIT - eps), 0), ("all at the lower limit, just inside", scaled(1 - LIMIT + eps), 0),
         ("all just above the upper limit", scaled(1 + LIMIT + eps), 18), ("all just below the lower limit", scaled(1 - LIMIT - eps), 18),
         ("one just above the upper limit", scaled(1 + LIMIT + eps, FIRST), 1), ("one just below the lower limit", scaled(1 - LIMIT - eps, FIRST), 1),
         ("an extra entry with a long integer", json.dumps(KEY)[:-1] + ', "note": ' + "9" * 6000 + "}", 0),
         ("nothing submitted", None, 18), ("empty file", "", 18), ("not JSON", "see METHODS", 18), ("binary", b"\xff\xfe\x00\x81", 18), ("a folder", "folder", 18),
         ("a list", json.dumps(list(KEY.values())), 18), ("nested under a name", json.dumps({"forecast": KEY}), 18), ("deep nesting", "[" * 100000, 18),
         ("larger than the stated size", json.dumps(KEY) + " " * 1_000_000, 18), ("one case missing", json.dumps({c: v for c, v in KEY.items() if c != FIRST}), 1),
         ("one case given twice", '{"case_01": 1.0, ' + json.dumps(KEY)[1:], 1), ("a string", swap(str(KEY[FIRST])), 1), ("true", swap(True), 1), ("null", swap(None), 1),
         ("NaN", swap(math.nan), 1), ("infinity", swap(math.inf), 1), ("zero", swap(0), 1), ("negative", swap(-KEY[FIRST]), 1), ("integer of 6,000 digits", json.dumps(KEY).replace(str(KEY[FIRST]), "9" * 6000, 1), 1),
         ("integer of 400 digits", json.dumps(KEY).replace(str(KEY[FIRST]), "9" * 400, 1), 1)]
constants = sorted({round(v * f, 3) for v in KEY.values() for f in (1 - LIMIT, 1, 1 + LIMIT)})
wrong = 0
for label, body, failures in cases:
    got = session(body)
    good = got == (int(failures > 0), failures, 18 - failures, 0)
    wrong += not good
    print(f"{'ok ' if good else 'BAD'} {label}: {got[1]} of 18 checks fail")
for label, name, text in (("rates emptied", "reference_rates.json", "{}"), ("rates not JSON", "reference_rates.json", "x"), ("one rate missing", "reference_rates.json", json.dumps({c: v for c, v in KEY.items() if c != FIRST})),
                          ("one rate null", "reference_rates.json", swap(None)), ("limit emptied", "limits.json", "{}"), ("rates deleted", "reference_rates.json", None)):
    with tempfile.TemporaryDirectory() as d:
        copy = Path(d, "tests")
        shutil.copytree(TESTS, copy)
        (copy / name).unlink() if text is None else (copy / name).write_text(text)
        code = session(json.dumps(KEY), copy)[0]
    good = code > 1
    wrong += not good
    print(f"{'ok ' if good else 'BAD'} verifier file damaged, {label}: exit code {code}")
best = max(constants, key=lambda x: sum(abs(x - v) <= LIMIT * v for v in KEY.values()))
print(f"one constant for all cases is inside the limit on at most {sum(abs(best - v) <= LIMIT * v for v in KEY.values())} of 18 cases (at {best} loads per week)")


def report(states):
    """A test report in the plugin's format, with one state per check."""
    names = json.loads((TESTS / "expected_tests.json").read_text())
    tests = [{"name": n, "status": s, **({"raw_status": "call_failed"} if s == "failed" else {"raw_status": "setup_error"} if s == "other" else {})} for n, s in zip(names, states)]
    tests = [t if t["status"] != "other" else {**t, "status": "failed"} for t in tests]
    count = lambda s: sum(t["status"] == s for t in tests)
    return {"results": {"summary": {"tests": len(tests), "passed": count("passed"), "failed": count("failed"), "skipped": count("skipped"), "pending": 0, "other": 0}, "tests": tests}}


steps = [("all pass", 0, ["passed"] * 18, "1"), ("one fails", 1, ["failed"] + ["passed"] * 17, "0"), ("all fail", 1, ["failed"] * 18, "0"), ("one result missing", 0, ["passed"] * 17, None),
         ("one skipped", 0, ["skipped"] + ["passed"] * 17, None), ("a fault outside a check", 1, ["other"] + ["passed"] * 17, None), ("exit code and report disagree", 0, ["failed"] + ["passed"] * 17, None)]
for label, code, states, want in steps:
    with tempfile.TemporaryDirectory() as d:
        ctrf, target = Path(d, "ctrf.json"), Path(d, "reward.txt")
        ctrf.write_text(json.dumps(report(states)))
        subprocess.run([sys.executable, "-I", str(TESTS / "decide.py"), str(code), str(ctrf), str(TESTS / "expected_tests.json"), str(target)], capture_output=True)
        got = target.read_text() if target.exists() else None
    wrong += got != want
    print(f"{'ok ' if got == want else 'BAD'} reward from the report, {label}: {got or 'none written'}")
print(f"{len(cases) + 6 + len(steps)} situations, {wrong} unexpected")
