"""Runs whole analyses on independent records of the same six sites and passes each forecast to the task's own checks.

    python3 calibrate.py <output folder> <noise seed> [<noise seed> ...]

For every seed: generate.py writes new records, truth.py computes the reference rates that belong to them (the sea averages
differ from seed to seed), a copy of tests/ gets those rates, and four programs are run and checked with test_outputs.py.
The limit in tests/limits.json is never touched. One line per program: passed or not, worst error, cases outside the limit.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "provenance"))
from generate import write
from truth import key

PROGRAMS = {"reference": ROOT / "solution/solve.py", "independent": HERE / "independent.py",
            "shortcut": ROOT / "solution/controls/shortcut/solve.py", "near-copy": ROOT / "solution/controls/near-copy/solve.py"}

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
for seed in map(int, sys.argv[2:]):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        write(tmp / "data", seed)
        cases, _, rate, se = key(tmp / "data", copies=200)
        shutil.copytree(ROOT / "tests", tmp / "tests")
        truth = {c["case"]: round(float(x), 3) for c, x in zip(cases, rate)}
        (tmp / "tests/reference_rates.json").write_text(json.dumps(truth))
        lines = [f"seed {seed}: largest standard error of the reference rates {max(se / rate):.3%}"]
        for name, program in PROGRAMS.items():
            app = tmp / name
            shutil.copytree(tmp / "data", app / "data")
            env = {**os.environ, "TASK_APP": str(app), "PYTHONDONTWRITEBYTECODE": "1"}
            t = time.time()
            subprocess.run([sys.executable, str(program)], env=env, check=True)
            t = time.time() - t
            check = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(tmp / "tests/test_outputs.py")],
                                   env=env, capture_output=True, text=True, cwd=tmp)
            failed = int((re.search(r"(\d+) failed", check.stdout) or [0, 0])[1])
            passed = int((re.search(r"(\d+) passed", check.stdout) or [0, 0])[1])
            assert failed + passed == 18 and check.returncode == int(failed > 0), check.stdout
            answer = json.loads((app / "forecast.json").read_text())
            error = {c["site"] + c["barges"]: answer[c["case"]] / truth[c["case"]] - 1 for c in cases}
            worst = max(error, key=lambda q: abs(error[q]))
            lines.append(f"seed {seed} {name:12s} {'PASS' if not failed else 'FAIL'}  worst {abs(error[worst]):.3f} at {worst:3s}  outside {failed:2d} of 18  [{t:.0f} s]  "
                         + " ".join(f"{q}:{e:+.3f}" for q, e in error.items()))
        text = "\n".join(lines) + "\n"
        (out / f"seed_{seed}.txt").write_text(text, encoding="utf-8", newline="\n")
        print(text, end="", flush=True)
