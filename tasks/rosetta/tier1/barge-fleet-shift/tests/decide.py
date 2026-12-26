"""Turn a complete test report into the reward. Any inconsistency stops without a reward."""
import json
import sys
from pathlib import Path


def decide(status, report, expected):
    counts, tests = report["summary"], report["tests"]
    if not expected or len(set(expected)) != len(expected):
        raise SystemExit("Invalid list of expected checks")
    if sorted(t["name"] for t in tests) != sorted(expected):
        raise SystemExit("Missing, duplicate or unexpected test result")
    outcomes = {("passed", None), ("failed", "call_failed")}
    if any((t["status"], t.get("raw_status")) not in outcomes for t in tests):
        raise SystemExit("Skipped test or verifier fault")
    failed = sum(t["status"] == "failed" for t in tests)
    if (
        counts["tests"] != len(expected)
        or (counts["passed"], counts["failed"]) != (len(expected) - failed, failed)
        or any(counts[k] for k in ("skipped", "pending", "other"))
        or status != int(failed > 0)
    ):
        raise SystemExit("Inconsistent test report")
    return "0" if failed else "1"


if __name__ == "__main__":
    code, ctrf, names, target = sys.argv[1:5]
    verdict = decide(int(code), json.loads(Path(ctrf).read_text())["results"], json.loads(Path(names).read_text()))
    Path(target).write_text(verdict)
