"""Checks of the grading code on constructed results.

Usage: python3 local_validate.py > local_validate.log

Exercises tests/grading.py and tests/write_reward.py without running any program:
every limit exactly on its boundary and just beyond it, in exact decimal text;
malformed result files; seasons without a result; damaged census keys; damaged
test reports. Prints one line per case and exits non-zero if a case is wrong.
"""
import json
import os
import subprocess
import sys
import tempfile
from decimal import Decimal, getcontext
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import grading  # noqa: E402

getcontext().prec = 80
CENSUS = grading.load_census(os.path.join(ROOT, "tests", "census_values.csv"))
Q = grading.QUANTITIES
N = 800
TINY = Fraction(1, 10**9)
bad = 0


def text(x):
    """Exact plain-decimal text of a fraction whose denominator divides a power of ten."""
    d = Decimal(x.numerator) / Decimal(x.denominator)
    s = format(d, "f")
    assert Fraction(s) == x and len(s) <= 40, (x, s)
    return s


def table(rows):
    """Result-file bytes from {quantity: (estimate, low, high)} given as fractions."""
    lines = ["quantity,estimate,ci_low,ci_high"] + [f"{q},{text(e)},{text(lo)},{text(hi)}" for q, (e, lo, hi) in rows.items()]
    return ("\n".join(lines) + "\n").encode()


def season(shift=None, half=None, only=None):
    """One season: every quantity at census x (1 + shift), half-width census x half (in units of the census)."""
    rows = {}
    for q in Q:
        t = CENSUS[q]
        s = (shift or {}).get(q, Fraction(0))
        h = (half or {}).get(q, 2 * Fraction(grading.ERROR_UNIT[q]))
        rows[q] = (t * (1 + s), t * (1 + s - h), t * (1 + s + h))
    return grading.parse_result(table(rows))


def expect(label, got, want):
    global bad
    ok = got == want
    bad += not ok
    print(f"{'ok ' if ok else 'BAD'} {label}: {got}")


def verdicts(results):
    return {f"{q}_{k}": grading.check(q, k, results, CENSUS)[0] for q in Q for k in grading.MEASURES}


# 1. a result exactly on the census value with a plain interval passes everything
base = [season() for _ in range(N)]
expect("all thirty-two checks pass for exact estimates with intervals of two error units", all(verdicts(base).values()), True)

# 2. every limit on its boundary and just beyond it, for every quantity
for q in Q:
    lim = grading.limits(q)
    b = lim["max_abs_mean_error"]
    expect(f"{q} mean error exactly {float(b):.6f} accepted", grading.check(q, "mean_error", [season({q: b})] * N, CENSUS)[0], True)
    expect(f"{q} mean error one billionth beyond rejected", grading.check(q, "mean_error", [season({q: b + TINY})] * N, CENSUS)[0], False)
    expect(f"{q} mean error exactly -{float(b):.6f} accepted", grading.check(q, "mean_error", [season({q: -b})] * N, CENSUS)[0], True)
    r = lim["max_rms_error"]
    both = [season({q: r})] * (N // 2) + [season({q: -r})] * (N // 2)
    expect(f"{q} rms error exactly {float(r):.6f} accepted", grading.check(q, "rms_error", both, CENSUS)[0], True)
    both = [season({q: r + TINY})] * (N // 2) + [season({q: -r})] * (N // 2)
    expect(f"{q} rms error just beyond rejected", grading.check(q, "rms_error", both, CENSUS)[0], False)
    miss = season({q: Fraction(1, 2)})                     # interval far from the census value
    need = 744
    expect(f"{q} coverage {need} of {N} accepted", grading.check(q, "coverage", [season()] * need + [miss] * (N - need), CENSUS)[0], True)
    expect(f"{q} coverage {need - 1} of {N} rejected", grading.check(q, "coverage", [season()] * (need - 1) + [miss] * (N - need + 1), CENSUS)[0], False)
    lo, hi = lim["min_half_width"], lim["max_half_width"]
    expect(f"{q} half-width exactly {float(lo):.6f} accepted", grading.check(q, "half_width", [season(half={q: lo})] * N, CENSUS)[0], True)
    expect(f"{q} half-width just under rejected", grading.check(q, "half_width", [season(half={q: lo - TINY})] * N, CENSUS)[0], False)
    expect(f"{q} half-width exactly {float(hi):.6f} accepted", grading.check(q, "half_width", [season(half={q: hi})] * N, CENSUS)[0], True)
    expect(f"{q} half-width just over rejected", grading.check(q, "half_width", [season(half={q: hi + TINY})] * N, CENSUS)[0], False)

# 3. an interval that ends exactly on the census value contains it
t = CENSUS["live_trees"]
edge = dict.fromkeys(Q)
for q in Q:
    edge[q] = (CENSUS[q] * Fraction(99, 100), CENSUS[q] * Fraction(98, 100), CENSUS[q])
expect("interval ending exactly on the census value counts as covering", grading.check("live_trees", "coverage", [grading.parse_result(table(edge))] * N, CENSUS)[0], True)
edge["live_trees"] = (t * Fraction(99, 100), t * Fraction(98, 100), t - Fraction(1, 1000))
expect("interval ending a thousandth of a tree below it does not", grading.check("live_trees", "coverage", [grading.parse_result(table(edge))] * N, CENSUS)[0], False)

# 4. seasons without a result
one_missing = base[:-1] + [None]
v = verdicts(one_missing)
expect("one season without a file: checks failed", sorted(k for k, ok in v.items() if not ok),
       ["live_trees_rms_error", "mean_dbh_in_rms_error"])
expect("no program at all: every check fails", any(verdicts(None).values()), False)
expect("all seasons without a file: every check fails", any(verdicts([None] * N).values()), False)

# 5. result files that are not the required table
good = table({q: (CENSUS[q], CENSUS[q] * Fraction(9, 10), CENSUS[q] * Fraction(11, 10)) for q in Q})
lines = good.decode().splitlines()


def rows_none(raw):
    res = grading.parse_result(raw)
    return "file" if res is None else sorted(q for q in Q if res[q] is None)


expect("well-formed file", rows_none(good), [])
expect("rows in another order", rows_none(("\n".join([lines[0]] + lines[:0:-1]) + "\n").encode()), [])
expect("no trailing newline", rows_none(good.rstrip(b"\n")), [])
expect("quoted fields", rows_none(good.replace(b"live_trees,", b'"live_trees",')), [])
expect("wrong header", rows_none(good.replace(b"quantity,estimate", b"name,estimate")), "file")
expect("row for an unknown quantity", rows_none(good + b"elm_live,1,0,2\n"), "file")
expect("missing row", rows_none(("\n".join(lines[:3] + lines[4:]) + "\n").encode()), ["mean_dbh_in"])
expect("repeated row", rows_none(good + lines[1].encode() + b"\n"), ["live_trees"])
for label, cell in (("NaN", "nan"), ("infinity", "inf"), ("exponent notation", "4.7865e5"), ("empty cell", ""), ("41 characters", "478650." + "0" * 34)):
    expect(f"estimate written as {label}", rows_none(good.replace(lines[1].encode(), f"live_trees,{cell},1,999999".encode())), ["live_trees"])
expect("40 characters accepted", rows_none(good.replace(lines[1].encode(), ("live_trees,478650." + "0" * 33 + ",1,999999").encode())), [])
expect("ci_low above estimate", rows_none(good.replace(lines[1].encode(), b"live_trees,478650,478651,999999")), ["live_trees"])
expect("zero-width interval is a valid row", rows_none(good.replace(lines[1].encode(), b"live_trees,478650,478650,478650")), [])
expect("not UTF-8", rows_none(good + b"\xff\xfe"), "file")
pad = good + b"\n" * (10_000 - len(good))
expect("exactly 10,000 bytes", rows_none(pad), [])
expect("10,001 bytes", rows_none(pad + b"\n"), "file")
expect("no file", rows_none(None), "file")

# 6. damaged census keys stop grading
head = "quantity,census_value\n"
body = [f"{q},{text(CENSUS[q])}" for q in Q]
for label, content in (("a quantity removed", head + "\n".join(body[:-1]) + "\n"), ("a value removed", head + "\n".join(body[:-1] + ["oak_pct,"]) + "\n"),
                       ("a value not a number", head + "\n".join(body[:-1] + ["oak_pct,twelve"]) + "\n"),
                       ("a quantity repeated", head + "\n".join(body + [body[0]]) + "\n"), ("empty file", "")):
    with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as fh:
        fh.write(content)
    try:
        grading.load_census(fh.name)
        outcome = "loaded"
    except grading.VerifierDataError:
        outcome = "verifier data error"
    os.unlink(fh.name)
    expect(f"census key with {label}", outcome, "verifier data error")

# 7. the reward writer: complete reports give 1 or 0, damaged reports give no reward
names = [f"test_outputs.py::test_{q}_{k}" for q in Q for k in grading.MEASURES]


def reward(tests, status, counts=None):
    summary = {"tests": len(tests), "passed": sum(t["status"] == "passed" for t in tests), "failed": sum(t["status"] == "failed" for t in tests),
               "skipped": sum(t["status"] == "skipped" for t in tests), "pending": 0, "other": 0}
    summary.update(counts or {})
    with tempfile.TemporaryDirectory() as d:
        json.dump({"results": {"summary": summary, "tests": tests}}, open(os.path.join(d, "ctrf.json"), "w"))
        out = os.path.join(d, "reward.txt")
        r = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "tests", "write_reward.py"), str(status), os.path.join(d, "ctrf.json"), out],
                           capture_output=True, text=True)
        return open(out).read() if os.path.exists(out) else f"no reward (exit {r.returncode})"


passed = [{"name": n, "status": "passed"} for n in names]
failed_one = [dict(t) for t in passed]
failed_one[5].update(status="failed", raw_status="call_failed")
expect("report with all checks passed, pytest status 0", reward(passed, 0), "1")
expect("report with one check failed, pytest status 1", reward(failed_one, 1), "0")
expect("report with a check missing, pytest status 0", reward(passed[:-1], 0), "no reward (exit 1)")
expect("report with a check listed twice", reward(passed + passed[:1], 0), "no reward (exit 1)")
skipped = [dict(t) for t in passed]
skipped[3].update(status="skipped")
expect("report with a skipped check", reward(skipped, 0), "no reward (exit 1)")
errored = [dict(t) for t in passed]
errored[3].update(status="failed", raw_status="setup_failed")
expect("report with a check that failed in setup", reward(errored, 1), "no reward (exit 1)")
expect("report all passed but pytest status 1", reward(passed, 1), "no reward (exit 1)")
expect("report with inconsistent counts", reward(passed, 0, {"passed": 31}), "no reward (exit 1)")

print(f"\ncases wrong: {bad}")
sys.exit(1 if bad else 0)
