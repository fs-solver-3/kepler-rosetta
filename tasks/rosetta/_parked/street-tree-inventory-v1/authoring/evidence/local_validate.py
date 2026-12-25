"""Runs the real verifier code on the shipped data outside a container.

For each case a result file is produced (reference, second analysis, the four
controls, incomplete analyses, malformed files, values exactly on each limit
and one millionth beyond it), tests/test_outputs.py is run by pytest with the CTRF plugin against a
scratch copy of tests/ whose two absolute paths point into the scratch
directory, and tests/write_reward.py turns the report into a reward.
Broken-key cases must leave no reward.

Usage: python3 local_validate.py > local_validate.log
"""
import os
import shutil
import subprocess
import sys
import tempfile

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "solution"), os.path.join(ROOT, "tests"), HERE]
import analyze  # noqa: E402
import grading  # noqa: E402
import incomplete  # noqa: E402
import second_analysis  # noqa: E402

DATA = os.path.join(ROOT, "environment", "data")
HEAD = "quantity,estimate,ci_low,ci_high\n"


def grade(result_text, key_edit=None, result_bytes=None):
    """Return (reward or None, failed check names)."""
    work = tempfile.mkdtemp(prefix="sti_")
    try:
        tests = os.path.join(work, "tests")
        shutil.copytree(os.path.join(ROOT, "tests"), tests, ignore=shutil.ignore_patterns("__pycache__"))
        sub = os.path.join(work, "estimates.csv")
        src = open(os.path.join(tests, "test_outputs.py"), encoding="utf-8").read()
        src = src.replace('"/app/estimates.csv"', repr(sub))
        src = src.replace('"/tests/census_values.csv"', repr(os.path.join(tests, "census_values.csv")))
        src = src.replace('sys.path.insert(0, "/tests")', f"sys.path.insert(0, {tests!r})")
        open(os.path.join(tests, "test_outputs.py"), "w", encoding="utf-8").write(src)
        if key_edit:
            key = os.path.join(tests, "census_values.csv")
            open(key, "w", encoding="utf-8").write(key_edit(open(key, encoding="utf-8").read()))
        if result_bytes is not None:
            open(sub, "wb").write(result_bytes)
        elif result_text is not None:
            open(sub, "w", encoding="utf-8", newline="").write(result_text)
        ctrf = os.path.join(work, "ctrf.json")
        reward = os.path.join(work, "reward.txt")
        run = subprocess.run(
            [sys.executable, "-I", "-m", "pytest", f"--rootdir={tests}", "-p", "no:cacheprovider", "--ctrf", ctrf,
             os.path.join(tests, "test_outputs.py"), "-rA", "-q"],
            capture_output=True, text=True, cwd=work)
        if run.returncode > 1:
            return None, [f"pytest exit {run.returncode}"]
        subprocess.run([sys.executable, "-I", os.path.join(tests, "write_reward.py"), str(run.returncode), ctrf, reward],
                       capture_output=True, text=True)
        if not os.path.exists(reward):
            return None, ["reward writer refused"]
        failed = sorted(line.split("::test_")[1].split(" ")[0] for line in run.stdout.splitlines() if line.startswith("FAILED"))
        return int(open(reward).read()), failed
    finally:
        shutil.rmtree(work, ignore_errors=True)


def to_text(table):
    return HEAD + "".join(f"{q},{e:.6f},{lo:.6f},{hi:.6f}\n" for q, e, lo, hi in table.itertuples(index=False))


def run_script(args):
    out = os.path.join(tempfile.mkdtemp(prefix="sti_out_"), "estimates.csv")
    subprocess.run([sys.executable] + args + [out], check=True, capture_output=True)
    return open(out, encoding="utf-8").read()


def with_interval(table, name, centre, rel_half):
    t = table.copy()
    row = t.quantity == name
    t.loc[row, ["estimate", "ci_low", "ci_high"]] = [centre, centre * (1 - rel_half), centre * (1 + rel_half)]
    return t


def main():
    frame = pd.read_csv(f"{DATA}/frame_blocks.csv")
    sample = pd.read_csv(f"{DATA}/sample_blocks.csv")
    trees = pd.read_csv(f"{DATA}/trees.csv", keep_default_na=False)
    census = grading.load_census(os.path.join(ROOT, "tests", "census_values.csv"))
    ref = analyze.estimate(frame, sample, trees)
    ctl = os.path.join(ROOT, "solution", "controls")
    ref_csv = os.path.join(tempfile.mkdtemp(prefix="sti_ref_"), "ref.csv")
    open(ref_csv, "w", newline="\n").write(to_text(ref))
    text = to_text(ref)
    lines = text.splitlines(True)

    def edit(name, col, value):
        t = ref.copy()
        t.loc[t.quantity == name, col] = value
        return t

    # Exact decimal endpoints for live_trees (census 485504, an integer):
    # error limit 0.0525 x 485504 = 25488.96; half-width limits 0.021 and 0.168
    # x 485504 = 10195.584 and 81564.672.
    def live(est, low, high):
        out = []
        for ln in lines:
            out.append(f"live_trees,{est},{low},{high}\n" if ln.startswith("live_trees,") else ln)
        return "".join(out)

    cases = [
        ("reference (solution/analyze.py)", run_script([os.path.join(ROOT, "solution", "analyze.py"), DATA]), 1),
        ("second analysis (tilting to the 2005 total, rating-rule detection)", to_text(second_analysis.estimate(frame, sample, trees)), 1),
        ("control shortcut", run_script([os.path.join(ctl, "shortcut", "shortcut.py"), DATA]), 0),
        ("control near-copy", run_script([os.path.join(ctl, "near-copy", "near_copy.py"), DATA]), 0),
        ("control perturbed", run_script([os.path.join(ctl, "perturbed", "perturb.py"), ref_csv]), 0),
        ("control published-answer", open(os.path.join(ctl, "published-answer", "published_values.csv")).read(), 0),
        ("incomplete: completed block faces scaled up per neighbourhood", to_text(incomplete.within_nta(frame, sample, trees)), 0),
        ("incomplete: diameters used as entered", to_text(incomplete.no_unit_fix(frame, sample, trees)), 0),
        ("incomplete: repeat uploads kept", to_text(incomplete.keep_duplicates(frame, sample, trees)), 0),
        ("incomplete: stage-1 size measure as written (passes on this sample, see README)", to_text(incomplete.protocol_stage1(frame, sample, trees)), 1),
        ("incomplete: unweighted condition ratings", to_text(incomplete.unweighted_rating(frame, sample, trees)), 0),
        ("no result file (nop)", None, 0),
        ("empty file", "", 0),
        ("header only", HEAD, 0),
        ("live_trees estimate exactly on the lower error limit", live("460015.04", "450000", "520000"), 1),
        ("live_trees estimate 0.000001 below the lower error limit", live("460015.039999", "450000", "520000"), 0),
        ("live_trees estimate exactly on the upper error limit", live("510992.96", "450000", "520000"), 1),
        ("live_trees estimate 0.000001 above the upper error limit", live("510992.960001", "450000", "520000"), 0),
        ("live_trees half-width exactly on the narrow limit", live("485504", "475308.416", "495699.584"), 1),
        ("live_trees half-width 0.000001 under the narrow limit", live("485504", "475308.416001", "495699.583999"), 0),
        ("live_trees half-width exactly on the wide limit", live("485504", "403939.328", "567068.672"), 1),
        ("live_trees half-width 0.000001 over the wide limit", live("485504", "403939.327999", "567068.672001"), 0),
        ("live_trees interval ending exactly at the census value", live("470000", "460000", "485504"), 1),
        ("live_trees interval ending 0.000001 short of the census value", live("470000", "460000", "485503.999999"), 0),
        ("scientific notation in one number (not plain decimal)", live("4.79e5", "460000", "500000"), 0),
        ("NaN estimate in one row", text.replace(f",{ref.estimate[7]:.6f},", ",nan,", 1), 0),
        ("inf upper end in one row", to_text(edit("oak_pct", "ci_high", float("inf"))), 0),
        ("one quantity missing", "".join(lines[:8]), 0),
        ("one quantity repeated", text + lines[1], 0),
        ("extra unknown row", text + "street_length,1,0,2\n", 0),
        ("rows in reverse order (valid)", HEAD + "".join(reversed(lines[1:])), 1),
        ("quoted fields and CRLF (valid)", "".join(",".join(f'"{x}"' for x in ln.strip().split(",")) + "\r\n" for ln in lines), 1),
        ("ci_low above estimate", to_text(edit("oak_pct", "ci_low", 13.5)), 0),
        ("file of 10,001 bytes", text + "\n" * (10001 - len(text.encode())), 0),
        ("file of exactly 10,000 bytes (valid)", text + "\n" * (10000 - len(text.encode())), 1),
    ]
    ok = True
    for name, body, want in cases:
        reward, failed = grade(body)
        ok &= reward == want
        print(f"{'ok ' if reward == want else 'BAD'} reward={reward} expected={want}  {name}" + (f"  failed: {', '.join(failed)}" if failed and len(failed) < 16 else ("  failed: all sixteen" if failed else "")), flush=True)
    for name, fn in [
        ("key: one quantity removed", lambda s: "".join(s.splitlines(True)[:-1])),
        ("key: value not a number", lambda s: s.replace("485504.0", "many")),
        ("key: value in scientific notation", lambda s: s.replace("485504.0", "4.85504e5")),
        ("key: file emptied", lambda s: ""),
    ]:
        reward, failed = grade(text, key_edit=fn)
        ok &= reward is None
        print(f"{'ok ' if reward is None else 'BAD'} reward={reward} expected=None  {name}  ({failed[0] if failed else ''})")
    reward, _ = grade(None, result_bytes=b"\xff\xfe\x00bad")
    ok &= reward == 0
    print(f"{'ok ' if reward == 0 else 'BAD'} reward={reward} expected=0  not UTF-8")
    print("ALL AS EXPECTED" if ok else "MISMATCH")
    table = ref.set_index("quantity")
    truth = pd.Series({k: float(v) for k, v in census.items()})
    print("\nReference on the shipped sample, percent of the census value:")
    print(pd.DataFrame({"error": 100 * (table.estimate - truth) / truth, "half_width": 100 * (table.ci_high - table.ci_low) / 2 / truth,
                        "error_limit": 100 * pd.Series({k: float(v) for k, v in grading.MAX_REL_ERROR.items()}),
                        "half_min": 100 * pd.Series({k: float(v[0]) for k, v in grading.HALF_WIDTH.items()}),
                        "half_max": 100 * pd.Series({k: float(v[1]) for k, v in grading.HALF_WIDTH.items()})}).loc[list(grading.QUANTITIES)].round(2).to_string())


if __name__ == "__main__":
    main()
