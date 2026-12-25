#!/bin/bash
set -eu
cd /
mkdir -p /logs
[ ! -L /logs ] && [ "$(stat -c %u /logs)" = 0 ] || exit 1
chmod go-w /logs
mkdir -p /logs/verifier
[ ! -L /logs/verifier ] && [ "$(stat -c %u /logs/verifier)" = 0 ] || exit 1
chmod 700 /logs/verifier
for output in /logs/verifier/ctrf.json /logs/verifier/reward.txt /logs/verifier/reward.json; do
    [ ! -e "$output" ] && [ ! -L "$output" ] || exit 1
done
status=0
python3 -I -m pytest --rootdir=/tests --ctrf /logs/verifier/ctrf.json /tests/test_outputs.py -rA || status=$?
if [ "$status" -gt 1 ]; then exit "$status"; fi  # verifier error: stop without a reward
python3 -I - "$status" <<'PY'
import json
import sys
from pathlib import Path

report = json.loads(Path("/logs/verifier/ctrf.json").read_text())["results"]
counts = report["summary"]
tests = report["tests"]
expected = {
    "count": "test_outputs.py::test_count",
}
checks = {
    name: [t["status"] for t in tests if t["name"] == test_id] == ["passed"]
    for name, test_id in expected.items()
}
if sorted(t["name"] for t in tests) != sorted(expected.values()):
    raise SystemExit("Missing, duplicate or unexpected test result")
outcomes = {("passed", None), ("failed", "call_failed")}
if any((t["status"], t.get("raw_status")) not in outcomes for t in tests):
    raise SystemExit("Check for a skipped test or a verifier fault")
passed = sum(checks.values())
failed = len(expected) - passed
if (
    counts["tests"] != len(expected)
    or (counts["passed"], counts["failed"]) != (passed, failed)
    or any(counts[k] for k in ("skipped", "pending", "other"))
    or int(sys.argv[1]) != int(failed > 0)
):
    raise SystemExit("Inconsistent test report")
Path("/logs/verifier/reward.txt").write_text("0" if failed else "1")
PY
