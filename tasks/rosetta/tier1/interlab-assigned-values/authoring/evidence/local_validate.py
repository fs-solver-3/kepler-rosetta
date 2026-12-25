"""Docker-free rehearsal of the verifier on the reference, the controls and edge cases.

    python local_validate.py <task_dir>

For every case it builds a scratch tree (app/, tests/, logs/), runs the solver
if there is one, then runs the shipped tests/test_outputs.py and
tests/write_reward.py exactly as tests/test.sh does, with only the two absolute
paths (/app/assigned_values.csv, /tests/truth.csv) redirected into the scratch
tree. It prints the reward, or "no reward" when the verifier stops itself.

This does not replace `harbor run -a oracle` / `-a nop`; it checks the grading
logic and the solvers, not the images.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

task = Path(sys.argv[1]).resolve()
py = sys.executable


def grade(scratch):
    tests = scratch / "tests"
    logs = scratch / "logs"
    logs.mkdir(exist_ok=True)
    for f in logs.iterdir():
        f.unlink()
    run = subprocess.run(
        [py, "-I", "-m", "pytest", f"--rootdir={tests}", "-p", "no:cacheprovider",
         "--ctrf", str(logs / "ctrf.json"), str(tests / "test_outputs.py"), "-q"],
        capture_output=True, text=True, cwd=scratch)
    if run.returncode > 1:
        return f"no reward (pytest exit {run.returncode})", run.stdout
    wr = subprocess.run([py, "-I", str(tests / "write_reward.py"), str(run.returncode),
                         str(logs / "ctrf.json"), str(logs / "reward.txt")],
                        capture_output=True, text=True)
    if wr.returncode != 0:
        return f"no reward (write_reward: {wr.stderr.strip()})", run.stdout
    return "reward " + (logs / "reward.txt").read_text(), run.stdout


def fresh():
    scratch = Path(tempfile.mkdtemp(prefix="ilv_"))
    (scratch / "app").mkdir()
    shutil.copytree(task / "tests", scratch / "tests")
    src = (scratch / "tests" / "test_outputs.py").read_text()
    src = src.replace('"/app/assigned_values.csv"', repr((scratch / "app" / "assigned_values.csv").as_posix()))
    src = src.replace('"/tests/truth.csv"', repr((scratch / "tests" / "truth.csv").as_posix()))
    (scratch / "tests" / "test_outputs.py").write_text(src)
    return scratch


def solve(scratch, script, *args):
    subprocess.run([py, str(script), *map(str, args)], check=True, capture_output=True)


def failures(stdout):
    return ", ".join(line.split("::")[1].split(" ")[0] for line in stdout.splitlines()
                     if line.startswith("FAILED")) or "-"


data = task / "environment" / "data"
sol = task / "solution"
rows = []

s = fresh()
out = s / "app" / "assigned_values.csv"
solve(s, sol / "analyze.py", data, out)
reference_text = out.read_text()
rows.append(("oracle (reference)",) + grade(s))

s = fresh()
rows.append(("nop (no output)",) + grade(s))

c = sol / "controls"
for name, script, args in [
    ("control shortcut", c / "shortcut" / "shortcut.py",
     [data / "results.csv", data / "reference_values.csv"]),
    ("control near-copy", c / "near-copy" / "near_copy.py", [data]),
    ("control perturbed", c / "perturbed" / "perturbed.py", [data]),
]:
    s = fresh()
    solve(s, script, *args, s / "app" / "assigned_values.csv")
    rows.append((name,) + grade(s))

lines = reference_text.splitlines()
edge = {
    "reference, CRLF -> LF line ends": "\n".join(lines) + "\n",
    "reference, fields quoted": "\n".join(
        [lines[0]] + [",".join(f'"{x}"' for x in ln.split(",")) for ln in lines[1:]]) + "\n",
    "malformed: wrong header": "\n".join(["id,value,lower,upper"] + lines[1:]) + "\n",
    "malformed: one row missing": "\n".join(lines[:-1]) + "\n",
    "malformed: duplicate row": "\n".join(lines + [lines[-1]]) + "\n",
    "malformed: extra unknown id": "\n".join(lines + ["M9999,1,0.9,1.1"]) + "\n",
    "malformed: nan value": "\n".join(lines[:1] + ["%s,nan,1,2" % lines[1].split(",")[0]] + lines[2:]) + "\n",
    "malformed: inf upper": "\n".join(lines[:1] + [",".join(lines[1].split(",")[:3] + ["inf"])] + lines[2:]) + "\n",
    "malformed: lower above value": "\n".join(
        lines[:1] + [",".join([p[0], p[1], p[3], p[3]]) for p in [lines[1].split(",")]] + lines[2:]) + "\n",
    "malformed: negative lower": "\n".join(
        lines[:1] + [",".join([p[0], p[1], "-1", p[3]]) for p in [lines[1].split(",")]] + lines[2:]) + "\n",
    "malformed: empty file": "",
    "lazy: infinite-width intervals": "\n".join(
        lines[:1] + [",".join([p[0], p[1], "1e-300", "1e300"]) for p in
                     (ln.split(",") for ln in lines[1:])]) + "\n",
}
for name, text in edge.items():
    s = fresh()
    (s / "app" / "assigned_values.csv").write_text(text, newline="")
    rows.append((name,) + grade(s))

s = fresh()
(s / "app" / "assigned_values.csv").write_text(reference_text, newline="")
(s / "app" / "METHODS.md").write_text("x")
rows.append(("reference with a METHODS.md present",) + grade(s))

# verifier faults: must leave no reward even with a correct submission
for name, mutate in [
    ("key: file missing", lambda p: p.unlink()),
    ("key: one record removed", lambda p: p.write_text("\n".join(p.read_text().splitlines()[:-1]) + "\n")),
    ("key: one value blanked", lambda p: p.write_text(p.read_text().replace(
        p.read_text().splitlines()[5], p.read_text().splitlines()[5].rsplit(",", 1)[0] + ","))),
]:
    s = fresh()
    (s / "app" / "assigned_values.csv").write_text(reference_text, newline="")
    mutate(s / "tests" / "truth.csv")
    rows.append((name,) + grade(s))

# report tampering: a passing report with one result removed must leave no reward
s = fresh()
(s / "app" / "assigned_values.csv").write_text(reference_text, newline="")
grade(s)
import json  # noqa: E402
rep = json.loads((s / "logs" / "ctrf.json").read_text())
rep["results"]["tests"] = rep["results"]["tests"][:-1]
(s / "logs" / "ctrf.json").write_text(json.dumps(rep))
wr = subprocess.run([py, "-I", str(s / "tests" / "write_reward.py"), "0",
                     str(s / "logs" / "ctrf.json"), str(s / "logs" / "r.txt")],
                    capture_output=True, text=True)
rows.append(("report: one result removed",
             "no reward" if wr.returncode and not (s / "logs" / "r.txt").exists() else "REWARD WRITTEN", ""))

for name, verdict, stdout in rows:
    print(f"{name:40s} {verdict:45s} failed checks: {failures(stdout)}")
