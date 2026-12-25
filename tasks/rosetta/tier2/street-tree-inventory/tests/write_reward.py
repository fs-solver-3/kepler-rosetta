"""Turn the pytest exit status and CTRF report into a reward.

Usage: python3 -I write_reward.py <pytest_status> <ctrf_json> <reward_path>

Writes 1 when all thirty-two checks passed and 0 when at least one failed. Any
inconsistency between the report and the expected checks is a verifier fault:
the script exits non-zero and writes nothing.
"""
import json
import sys
from pathlib import Path

status, ctrf_path, reward_path = int(sys.argv[1]), sys.argv[2], sys.argv[3]

QUANTITIES = (
    "live_trees",
    "dead_and_stumps",
    "mean_dbh_in",
    "large_trees",
    "poor_condition_pct",
    "planetree_live",
    "manhattan_live",
    "oak_pct",
)
report = json.loads(Path(ctrf_path).read_text())["results"]
counts = report["summary"]
tests = report["tests"]
expected = {
    f"{name}_{kind}": f"test_outputs.py::test_{name}_{kind}"
    for name in QUANTITIES
    for kind in ("mean_error", "rms_error", "coverage", "half_width")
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
    or status != int(failed > 0)
):
    raise SystemExit("Inconsistent test report")
Path(reward_path).write_text("0" if failed else "1")
