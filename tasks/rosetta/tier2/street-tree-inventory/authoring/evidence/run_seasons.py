"""Run an estimation program on a set of seasons and grade it with tests/grading.py.

Usage: python3 run_seasons.py PROGRAM LABEL SET [WORKERS]
  SET is calibration, held_out or example (authoring/provenance/seeds.py).
Seasons are drawn with tests/seasons.py and cached in $STI_CACHE (default
/tmp/sti_cache); result files go to $STI_CACHE/results/LABEL/SET. The summary is
printed and written to authoring/evidence/runs/LABEL_SET.txt.
The verifier runs the same program, on the same seasons, inside the sandbox; this
script runs it as an ordinary process so that many analyses can be compared quickly.
"""
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "tests"), os.path.join(ROOT, "authoring", "provenance")]
import grading  # noqa: E402
import seasons  # noqa: E402
import seeds  # noqa: E402

CACHE = os.environ.get("STI_CACHE", "/tmp/sti_cache")
SETS = {"calibration": seeds.CALIBRATION, "held_out": seeds.HELD_OUT, "example": [seeds.EXAMPLE_SEED]}
TIME_LIMIT = 30
_pop = None


def season_dir(seed, params=None):
    """Directory with the three files of a season, drawn on first use."""
    global _pop
    d = os.path.join(CACHE, "seasons", str(seed))
    if not os.path.exists(os.path.join(d, "trees.csv")):
        if _pop is None:
            _pop = seasons.load_population(os.path.join(ROOT, "tests", "population"))
        os.makedirs(d, exist_ok=True)
        sample_rows, tree_rows = seasons.draw_season(_pop, seed, params)
        sample_bytes, trees_bytes = seasons.season_files(sample_rows, tree_rows)
        open(os.path.join(d, "sample_blocks.csv"), "wb").write(sample_bytes)
        frame = os.path.join(d, "frame_blocks.csv")
        if not os.path.exists(frame):
            os.symlink(os.path.join(ROOT, "tests", "population", "frame_blocks.csv"), frame)
        open(os.path.join(d, "trees.csv"), "wb").write(trees_bytes)
    return d


def run_one(program, out_dir, seed, d):
    out = os.path.join(out_dir, f"{seed}.csv")
    flag = out + ".status"
    if os.path.exists(flag):
        return open(flag).read()
    if os.path.exists(out):
        os.remove(out)
    env = dict(os.environ, OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="2", MKL_NUM_THREADS="2")
    t0 = time.time()
    try:
        r = subprocess.run([sys.executable, program, d, out], cwd="/", stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.PIPE, timeout=TIME_LIMIT * 5, env=env)
        status = "ok" if r.returncode == 0 else "exit %d %s" % (r.returncode, r.stderr.decode(errors="replace").strip().splitlines()[-1:])
    except subprocess.TimeoutExpired:
        status = "timeout"
    status = f"{status}\t{time.time() - t0:.1f}"
    open(flag, "w").write(status)
    return status


def load_results(out_dir, seed_list):
    results = []
    for seed in seed_list:
        out = os.path.join(out_dir, f"{seed}.csv")
        status = open(out + ".status").read().split("\t")[0] if os.path.exists(out + ".status") else "missing"
        raw = open(out, "rb").read() if status == "ok" and os.path.exists(out) else None
        results.append(grading.parse_result(raw))
    return results


def summary(results, census):
    lines = [f"{'quantity':20s} {'mean_err%':>9s} {'rms_err%':>8s} {'coverage':>8s} {'half%':>7s}   failed checks"]
    failed_all = []
    for name in grading.QUANTITIES:
        m = grading.measures(name, results, census)
        n = m["n"]
        failed = [k for k in grading.MEASURES if not grading.check(name, k, results, census)[0]]
        failed_all += [f"{name}_{k}" for k in failed]
        lines.append(f"{name:20s} {100 * float(m['sum_error'] / n):+9.3f} {100 * float(m['sum_square'] / n) ** 0.5:8.3f} "
                     f"{m['covered'] / n:8.4f} {100 * float(m['sum_half'] / n):7.3f}   {' '.join(failed)}")
    unusable = sum(r is None for r in results)
    lines.append(f"seasons {len(results)}, without a valid file {unusable}; reward {0 if failed_all else 1}; checks failed {len(failed_all)} of 32")
    return "\n".join(lines), failed_all


def main(program, label, set_name, workers=2):
    seed_list = SETS[set_name]
    out_dir = os.path.join(CACHE, "results", label, set_name)
    os.makedirs(out_dir, exist_ok=True)
    dirs = [season_dir(s) for s in seed_list]
    with ThreadPoolExecutor(workers) as ex:
        statuses = list(ex.map(lambda sd: run_one(os.path.abspath(program), out_dir, *sd), zip(seed_list, dirs)))
    times = sorted(float(s.split("\t")[1]) for s in statuses)
    bad = [(seed, s.split("\t")[0]) for seed, s in zip(seed_list, statuses) if not s.startswith("ok")]
    census = grading.load_census(os.path.join(ROOT, "tests", "census_values.csv"))
    text, failed = summary(load_results(out_dir, seed_list), census)
    head = f"{label} on the {set_name} seasons ({len(seed_list)})\nrun time per season, s: median {times[len(times) // 2]:.1f}, max {times[-1]:.1f}; runs that did not end normally: {len(bad)} {bad[:5]}"
    print(head + "\n" + text)
    os.makedirs(os.path.join(HERE, "runs"), exist_ok=True)
    with open(os.path.join(HERE, "runs", f"{label}_{set_name}.txt"), "w", encoding="utf-8") as fh:
        fh.write(head + "\n" + text + "\n")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 2)
