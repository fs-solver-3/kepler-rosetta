"""Run /app/estimate.py on the held-out seasons and grade four measures per quantity.

The program is copied into a fresh working directory of a sandbox user for every
season, together with a directory `season` holding the three files of that season,
and run there as `python3 estimate.py season estimates.csv`. Up to four seasons run
at a time, one for every two CPUs the verifier has. Thirty-two checks are
reported: mean error, root mean square error, coverage and half-width for each of
the eight quantities.

Reward-0 outcomes: no program, a program over the size limit, seasons without a
valid result file, measures outside the limits. Verifier faults, which stop pytest
with return code 3 so that no reward is written: missing or malformed sealed data,
a held-out season that does not reproduce its recorded digest, a sandbox that
cannot be set up, an interpreter that cannot be started, a storage error.
"""
import csv
import os
import queue
import shutil
import stat
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from rewardkit import Worker, WorkerError, WorkerSetupError

sys.path.insert(0, "/tests")
import grading  # noqa: E402
import seasons  # noqa: E402

PROGRAM = Path("/app/estimate.py")
POPULATION = "/tests/population"
CENSUS = "/tests/census_values.csv"
DIGESTS = "/tests/season_digests.csv"
STAGE_ROOT = Path("/tests/_stage")
MAX_WORKERS = 4           # seasons run at a time when the verifier has two CPUs for each
# The held-out seasons are fixed here, independently of the digest file.
FIRST_SEED = 20160001
N_SEASONS = 800
TIME_LIMIT = 30            # seconds allowed to one run of the program
MAX_FAILED_SEASONS = 10    # after this many seasons without a valid file the rest are not run
THREADS = {"OMP_NUM_THREADS": "2", "OPENBLAS_NUM_THREADS": "2", "MKL_NUM_THREADS": "2"}

# Trusted driver, started with python3 -I inside the sandbox. It prints READY
# before the program is launched, so a sandbox that cannot start Python is told
# apart from a program that fails, and NOLAUNCH when the interpreter for the
# program cannot be started at all, which is a fault of the verifier and not of
# the program; it then reports how the program ended and returns the result file
# on standard output.
DRIVER = r"""
import errno, os, stat, subprocess, sys
print("READY", flush=True)
try:
    done = subprocess.run([sys.executable, "estimate.py", "season", "estimates.csv"], stdin=subprocess.DEVNULL,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=%(limit)d)
    code = str(done.returncode)
except subprocess.TimeoutExpired:
    code = "timeout"
except OSError:
    print("NOLAUNCH", flush=True)
    raise SystemExit(0)
print("EXIT", code, flush=True)
if code == "0":
    try:
        fd = os.open("estimates.csv", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        print("NOFILE", flush=True)
    except OSError as exc:
        print("NOFILE" if exc.errno == errno.ELOOP else "READERROR", flush=True)
    else:
        with os.fdopen(fd, "rb") as fh:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                print("NOFILE", flush=True)
            else:
                try:
                    data = fh.read(%(max_bytes)d + 1)
                except OSError:
                    print("READERROR", flush=True)
                else:
                    print("DATA", len(data), flush=True)
                    sys.stdout.buffer.write(data)
                    sys.stdout.buffer.flush()
""" % {"limit": TIME_LIMIT, "max_bytes": grading.MAX_BYTES}
assert "'" not in DRIVER
SCRIPT = "exec python3 -I -c '" + DRIVER + "'"


def _fault(message):
    pytest.exit(message, returncode=3)


def _workers():
    """Seasons to run at a time: one for every two CPUs this container may use, at most MAX_WORKERS.

    The number changes only how long grading takes; every season is run in the same
    way and the results are put together in season order.
    """
    cpus = len(os.sched_getaffinity(0))
    for quota_file, period_file in (("/sys/fs/cgroup/cpu.max", None),
                                    ("/sys/fs/cgroup/cpu/cpu.cfs_quota_us", "/sys/fs/cgroup/cpu/cpu.cfs_period_us")):
        try:
            if period_file is None:
                quota, period = Path(quota_file).read_text().split()
            else:
                quota, period = Path(quota_file).read_text().strip(), Path(period_file).read_text().strip()
            if quota not in ("max", "-1"):
                cpus = min(cpus, int(quota) // int(period))
            break
        except (OSError, ValueError, ZeroDivisionError):
            continue
    return max(1, min(MAX_WORKERS, cpus // 2))


class _Fault(Exception):
    """A verifier fault met while a season runs in a worker thread; reported from the main thread."""


@pytest.fixture(scope="module")
def census():
    try:
        return grading.load_census(CENSUS)
    except grading.VerifierDataError as exc:
        _fault(f"Invalid verifier data: {exc}")


@pytest.fixture(scope="module")
def sealed(census):
    """Population and the recorded digest of every held-out season."""
    try:
        population = seasons.load_population(POPULATION)
        with open(DIGESTS, newline="", encoding="utf-8") as fh:
            rows = list(csv.reader(fh))
    except (OSError, ValueError, AssertionError, EOFError, IndexError, csv.Error) as exc:
        _fault(f"Invalid verifier data: {exc!r}")
    if not rows or rows[0] != ["seed", "sha256"]:
        _fault("Invalid verifier data: digest header")
    digests = {}
    for row in rows[1:]:
        if len(row) != 2 or not row[0].isdigit() or row[0] in digests or len(row[1]) != 64:
            _fault("Invalid verifier data: digest record")
        digests[row[0]] = row[1]
    wanted = [str(FIRST_SEED + i) for i in range(N_SEASONS)]
    if sorted(digests) != sorted(wanted):
        _fault("Invalid verifier data: digests do not match the held-out seasons")
    try:
        if seasons.census_values(population) != _census_text():
            _fault("Invalid verifier data: census values do not match the population")
    except (OSError, ValueError, ZeroDivisionError, IndexError, csv.Error) as exc:
        _fault(f"Invalid verifier data: {exc!r}")
    return population, digests


def _census_text():
    with open(CENSUS, newline="", encoding="utf-8") as fh:
        return {row[0]: row[1] for row in list(csv.reader(fh))[1:]}


def _submitted():
    """True when /app/estimate.py is a regular file within the size limit."""
    try:
        if PROGRAM.parent.is_symlink():
            return False
        info = PROGRAM.lstat()
    except FileNotFoundError:
        return False
    except OSError:
        _fault("Cannot inspect submission")
    return stat.S_ISREG(info.st_mode) and info.st_size <= grading.MAX_PROGRAM_BYTES


def _run_season(worker, stage):
    """Result of one run: parsed table, or None when the season has no valid file."""
    try:
        result = worker.run(SCRIPT, files=[PROGRAM, stage], timeout_sec=TIME_LIMIT + 30)
    except WorkerError as exc:
        if exc.__cause__ is not None:
            raise _Fault("Sandbox copy failed") from exc
        return None  # the whole run timed out or wrote too much
    except WorkerSetupError as exc:
        raise _Fault("Sandbox isolation failed") from exc
    except OSError as exc:
        raise _Fault("Sandbox setup failed") from exc
    out = result.stdout
    if not out.startswith(b"READY\n"):
        raise _Fault("Cannot confirm interpreter startup")
    if out[len(b"READY\n"):].startswith(b"NOLAUNCH\n"):
        raise _Fault("Cannot start the interpreter for the program")
    if result.returncode != 0:
        return None
    lines = out[len(b"READY\n"):].split(b"\n", 2)
    if len(lines) < 2 or lines[0] != b"EXIT 0":
        return None
    if lines[1] == b"READERROR":
        raise _Fault("Read failed")
    if not lines[1].startswith(b"DATA ") or len(lines) != 3:
        return None
    try:
        size = int(lines[1][5:])
    except ValueError:
        return None
    if size != len(lines[2]):
        return None
    return grading.parse_result(lines[2])


@pytest.fixture(scope="module")
def results(sealed):
    """One parsed result per held-out season, or None when no program was submitted.

    Several seasons run at a time (_workers), each in its own sandbox user and working
    directory. Once MAX_FAILED_SEASONS seasons have gone without a valid file no
    further season is started, and every season after the one that reached that
    number counts as not run, so the outcome does not depend on which run ended first.
    """
    population, digests = sealed
    if not _submitted():
        return None
    workers = _workers()
    slots = queue.SimpleQueue()
    try:
        if STAGE_ROOT.exists():
            shutil.rmtree(STAGE_ROOT)
        for k in range(workers):
            stage = STAGE_ROOT / str(k) / "season"
            stage.mkdir(parents=True)
            shutil.copyfile(os.path.join(POPULATION, "frame_blocks.csv"), stage / "frame_blocks.csv")
            slots.put(stage)
    except OSError as exc:
        _fault(f"Cannot stage seasons: {exc!r}")
    worker = Worker(env=THREADS)
    lock = threading.Lock()
    stop = threading.Event()
    failed = [0]

    def season(i):
        if stop.is_set():
            return None
        seed = FIRST_SEED + i
        try:
            sample_rows, tree_rows = seasons.draw_season(population, seed)
            sample_bytes, trees_bytes = seasons.season_files(sample_rows, tree_rows)
            if seasons.digest(sample_bytes, trees_bytes) != digests[str(seed)]:
                raise _Fault(f"Held-out season {seed} does not reproduce its recorded digest")
            stage = slots.get()
            try:
                try:
                    (stage / "sample_blocks.csv").write_bytes(sample_bytes)
                    (stage / "trees.csv").write_bytes(trees_bytes)
                except OSError as exc:
                    raise _Fault(f"Cannot stage seasons: {exc!r}") from exc
                parsed = _run_season(worker, stage)
            finally:
                slots.put(stage)
        except _Fault:
            stop.set()
            raise
        if parsed is None:
            with lock:
                failed[0] += 1
                if failed[0] >= MAX_FAILED_SEASONS:
                    stop.set()
        return parsed

    try:
        with ThreadPoolExecutor(workers) as pool:
            ran = list(pool.map(season, range(N_SEASONS)))
    except _Fault as exc:
        _fault(str(exc))
    out, missing = [], 0
    for parsed in ran:
        if missing >= MAX_FAILED_SEASONS:
            parsed = None
        missing += parsed is None
        out.append(parsed)
    return out


def _check(name, kind, results, census):
    ok, detail = grading.check(name, kind, results, census)
    assert ok, detail


def test_live_trees_mean_error(results, census):
    _check("live_trees", "mean_error", results, census)


def test_live_trees_rms_error(results, census):
    _check("live_trees", "rms_error", results, census)


def test_live_trees_coverage(results, census):
    _check("live_trees", "coverage", results, census)


def test_live_trees_half_width(results, census):
    _check("live_trees", "half_width", results, census)


def test_dead_and_stumps_mean_error(results, census):
    _check("dead_and_stumps", "mean_error", results, census)


def test_dead_and_stumps_rms_error(results, census):
    _check("dead_and_stumps", "rms_error", results, census)


def test_dead_and_stumps_coverage(results, census):
    _check("dead_and_stumps", "coverage", results, census)


def test_dead_and_stumps_half_width(results, census):
    _check("dead_and_stumps", "half_width", results, census)


def test_mean_dbh_in_mean_error(results, census):
    _check("mean_dbh_in", "mean_error", results, census)


def test_mean_dbh_in_rms_error(results, census):
    _check("mean_dbh_in", "rms_error", results, census)


def test_mean_dbh_in_coverage(results, census):
    _check("mean_dbh_in", "coverage", results, census)


def test_mean_dbh_in_half_width(results, census):
    _check("mean_dbh_in", "half_width", results, census)


def test_large_trees_mean_error(results, census):
    _check("large_trees", "mean_error", results, census)


def test_large_trees_rms_error(results, census):
    _check("large_trees", "rms_error", results, census)


def test_large_trees_coverage(results, census):
    _check("large_trees", "coverage", results, census)


def test_large_trees_half_width(results, census):
    _check("large_trees", "half_width", results, census)


def test_poor_condition_pct_mean_error(results, census):
    _check("poor_condition_pct", "mean_error", results, census)


def test_poor_condition_pct_rms_error(results, census):
    _check("poor_condition_pct", "rms_error", results, census)


def test_poor_condition_pct_coverage(results, census):
    _check("poor_condition_pct", "coverage", results, census)


def test_poor_condition_pct_half_width(results, census):
    _check("poor_condition_pct", "half_width", results, census)


def test_planetree_live_mean_error(results, census):
    _check("planetree_live", "mean_error", results, census)


def test_planetree_live_rms_error(results, census):
    _check("planetree_live", "rms_error", results, census)


def test_planetree_live_coverage(results, census):
    _check("planetree_live", "coverage", results, census)


def test_planetree_live_half_width(results, census):
    _check("planetree_live", "half_width", results, census)


def test_manhattan_live_mean_error(results, census):
    _check("manhattan_live", "mean_error", results, census)


def test_manhattan_live_rms_error(results, census):
    _check("manhattan_live", "rms_error", results, census)


def test_manhattan_live_coverage(results, census):
    _check("manhattan_live", "coverage", results, census)


def test_manhattan_live_half_width(results, census):
    _check("manhattan_live", "half_width", results, census)


def test_oak_pct_mean_error(results, census):
    _check("oak_pct", "mean_error", results, census)


def test_oak_pct_rms_error(results, census):
    _check("oak_pct", "rms_error", results, census)


def test_oak_pct_coverage(results, census):
    _check("oak_pct", "coverage", results, census)


def test_oak_pct_half_width(results, census):
    _check("oak_pct", "half_width", results, census)
