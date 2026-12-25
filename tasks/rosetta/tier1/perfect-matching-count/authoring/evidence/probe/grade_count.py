#!/usr/bin/env python3
"""Grade one attempt's answer.json against the sealed count with the same rule
as tests/test_outputs.py. Usage: grade_count.py <answer.json> <truth.json>.
Exit 0 = solve, 1 = not a solve. Used by run_probe.sh for early stopping; the
reported grades are re-taken through the real verifier image."""
import json
import stat
import sys
from pathlib import Path


def answer_integer(token):
    try:
        return int(token)
    except ValueError:
        return None


def unique_pairs(pairs):
    out = {}
    for key, value in pairs:
        out[key] = None if key in out else value
    return out


answer, truth = Path(sys.argv[1]), Path(sys.argv[2])
want = json.loads(truth.read_text())["count"]
try:
    if not stat.S_ISREG(answer.lstat().st_mode) or answer.lstat().st_size > 100000:
        print(f"{answer}: FAIL (not a regular file within the size limit)")
        sys.exit(1)
    got = json.loads(answer.read_bytes(), parse_int=answer_integer, object_pairs_hook=unique_pairs)
except FileNotFoundError:
    print(f"{answer}: FAIL (no answer file)")
    sys.exit(1)
except ValueError:
    print(f"{answer}: FAIL (malformed JSON)")
    sys.exit(1)
ok = type(got) is dict and type(got.get("count")) is int and got["count"] == want
shown = got.get("count") if type(got) is dict else got
print(f"{answer}: {'SOLVE' if ok else 'FAIL'} (count={shown})")
sys.exit(0 if ok else 1)
