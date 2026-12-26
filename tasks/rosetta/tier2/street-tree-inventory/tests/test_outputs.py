"""Run /app/estimate.py on the held-out seasons and grade four measures per quantity.

The program is copied into a fresh working directory of a sandbox user for every
season, together with a directory `season` holding the three files of that season,
and run there as `python3 estimate.py season estimates.csv`. Up to four seasons run
at a time, one for every two CPUs the verifier has. Thirty-two checks are
reported: mean error, root mean square error, coverage and half-width for each of
the eight quantities.

What counts against the program and what is a fault of the verifier is decided by
one event, the start of the program. The interpreter that runs the program tells
the trusted driver when it has opened the program file, and again when it has
compiled it and is about to execute its first statement; it then waits until the
driver has put RUN on record. Nothing the program does can come before that
record.

Before RUN nothing of the program has run, so a failure is a verifier fault:
pytest stops with return code 3 and no reward is written. Faults are missing or
malformed sealed data, a held-out season that does not reproduce its recorded
digest, a sandbox that cannot be set up, a driver that does not start, a copied
file that cannot be read back or differs from what was copied, an interpreter that
cannot be started, that cannot open the program file or that ends before the first
statement of a program that compiles, and a run that is stopped for time before
RUN. One outcome before RUN is the program's: a file that is not runnable Python
source (it does not compile, compiling it uses up the time limit, or the
interpreter would take it for compiled bytecode or an archive) gives a season
without a valid file.

After RUN the season is the program's. A non-zero exit status, an overrun, a
missing or malformed result file, and a driver that was stopped or killed while the
program ran all give a season without a valid file, whatever caused them. The one
fault left is an input/output error that the driver itself meets, when it reads
the result file or when it reads the copied files again after a run that gave no
result.

Reward 0: no program, a program over the size limit, seasons without a valid
file, measures outside the limits.
"""
import csv
import hashlib
import json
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

# Start-up module of the interpreter that runs the program. The driver puts it on
# that interpreter's path as sitecustomize.py, so it is imported before the program
# file is opened. It writes O when the interpreter has opened the program file for
# compiling, and R when the compiled program is about to be executed; after R it
# waits for the driver's answer, so the first statement of the program runs only
# once the driver has recorded the start. It takes its two settings out of the
# environment and its directory off the module path, and the driver removes the
# directory before it answers: the program finds the environment, the module path
# and the working directory as if the module had not been there.
HOOK = r"""
import os
import sys


def _arm():
    try:
        out_fd, in_fd, path = os.environ.pop("STREET_TREE_START").split(",", 2)
        out_fd, in_fd = int(out_fd), int(in_fd)
    except (KeyError, ValueError):
        return
    here = os.environ.pop("PYTHONPATH", None)
    if here in sys.path:
        sys.path.remove(here)
    waiting = [True]

    def hook(event, args):
        if waiting[0]:
            try:
                if event == "compile" and args[0] is None and args[1] == path:
                    os.write(out_fd, b"O")
                elif event == "exec" and args[0].co_filename == path:
                    waiting[0] = False
                    os.write(out_fd, b"R")
                    os.close(out_fd)
                    os.read(in_fd, 1)
                    os.close(in_fd)
            except Exception:
                pass

    sys.addaudithook(hook)


_arm()
del _arm
"""

# Trusted driver, started with python3 -I inside the sandbox. Arguments: the SHA-256
# digests of the program and of the three season files as the verifier holds them.
# Standard output, one line each:
#   READY      the driver runs
#   STORAGE    a copied file cannot be read back or differs from what was copied, or
#              the driver cannot write its own files                          (fault)
#   REJECTED   the file is not runnable Python source          (season without a file)
#   NOLAUNCH   the interpreter for the program cannot be started              (fault)
#   NOSTART    that interpreter did not reach the program's first statement   (fault)
#   RUN        the program is about to execute its first statement; also written to
#              standard error, which the verifier still has when the whole run is
#              stopped for time
#   EXIT code  how the program ended: its exit status, or "timeout"
#   then DATA n and the n bytes of the result file, NOFILE, or after an input/output
#   error READERROR (result file) or STORAGE (copied files read again)        (fault)
# Only an input/output error (EIO) counts as a fault after RUN: the program owns its
# working directory and can make any file there missing, unreadable or something
# else than a regular file, but it cannot make a regular file give that error.
DRIVER = r"""
import errno, hashlib, importlib.util, os, select, shutil, stat, subprocess, sys, tempfile, time, warnings, zipimport

LIMIT = %(limit)d
HOOK = %(hook)s
COPIED = ("estimate.py", "season/frame_blocks.csv", "season/sample_blocks.csv", "season/trees.csv")


def say(*words):
    sys.stdout.write(" ".join(words) + "\n")
    sys.stdout.flush()


def stop(word):
    say(word)
    raise SystemExit(0)


def content(name, most):
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as fh:
            return fh.read(most) if stat.S_ISREG(os.fstat(fd).st_mode) else None
    except OSError as exc:
        if exc.errno == errno.EIO:
            raise
        return None


def compiles(source):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            compile(source, COPIED[0], "exec", dont_inherit=True)
    except Exception:
        return False
    return True


say("READY")
sizes = []
try:
    for name, digest in zip(COPIED, sys.argv[1:], strict=True):
        data = content(name, 1 << 30)
        if data is None or hashlib.sha256(data).hexdigest() != digest:
            stop("STORAGE")
        sizes.append(len(data))
        if name == COPIED[0]:
            source = data
except OSError:
    stop("STORAGE")
path = os.path.abspath(COPIED[0])
try:
    zipimport.zipimporter(path)
    plain = False
except ImportError:
    plain = source[:2] != importlib.util.MAGIC_NUMBER[:2]
except Exception:
    plain = False
if not plain:
    stop("REJECTED")
try:
    hook_dir = tempfile.mkdtemp(prefix=".start-", dir=os.getcwd())
    with open(os.path.join(hook_dir, "sitecustomize.py"), "w") as fh:
        fh.write(HOOK)
    up_r, up_w = os.pipe()
    down_r, down_w = os.pipe()
except OSError:
    stop("STORAGE")
env = dict(os.environ, PYTHONPATH=hook_dir, STREET_TREE_START=",".join((str(up_w), str(down_r), path)))
began = time.monotonic()
try:
    child = subprocess.Popen([sys.executable, COPIED[0], "season", "estimates.csv"], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, pass_fds=(up_w, down_r), env=env)
except OSError:
    stop("NOLAUNCH")
os.close(up_w)
os.close(down_r)
seen, overran = b"", False
while b"R" not in seen:
    left = began + LIMIT - time.monotonic()
    if left <= 0 or not select.select([up_r], [], [], left)[0]:
        overran = True
        break
    piece = os.read(up_r, 16)
    if not piece:
        break
    seen += piece
if b"R" not in seen:
    child.kill()
    child.wait()
    shutil.rmtree(hook_dir, ignore_errors=True)
    if b"O" in seen and (overran or not compiles(source)):
        stop("REJECTED")
    stop("NOSTART")
try:
    shutil.rmtree(hook_dir)
except OSError:
    child.kill()
    child.wait()
    stop("STORAGE")
say("RUN")
sys.stderr.write("RUN\n")
sys.stderr.flush()
try:
    os.write(down_w, b"A")
    os.close(down_w)
except OSError:
    pass
try:
    code = str(child.wait(timeout=max(0.0, began + LIMIT - time.monotonic())))
except subprocess.TimeoutExpired:
    child.kill()
    child.wait()
    code = "timeout"
say("EXIT", code)
if code == "0":
    try:
        data = content("estimates.csv", %(max_bytes)d + 1)
    except OSError:
        stop("READERROR")
    if data is not None:
        say("DATA", str(len(data)))
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()
        raise SystemExit(0)
try:
    for name, size in zip(COPIED, sizes, strict=True):
        content(name, size + 1)
except OSError:
    stop("STORAGE")
say("NOFILE")
""" % {"limit": TIME_LIMIT, "max_bytes": grading.MAX_BYTES, "hook": json.dumps(HOOK)}
assert "'" not in DRIVER
SCRIPT = "exec python3 -I -c '" + DRIVER + "'"
NOT_STARTED = {
    b"STORAGE": "A file copied into the sandbox cannot be read back as it was copied",
    b"NOLAUNCH": "Cannot start the interpreter for the program",
    b"NOSTART": "The interpreter did not reach the first statement of the program",
}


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
    """Bytes of /app/estimate.py, or None when there is no regular file of that name within the size limit.

    Every step is taken with a call that reports a storage error instead of answering
    "no": a missing file earns zero, a file that cannot be inspected or read is a fault.
    """
    try:
        if stat.S_ISLNK(os.lstat(PROGRAM.parent).st_mode):
            return None
        info = os.lstat(PROGRAM)
        if not stat.S_ISREG(info.st_mode) or info.st_size > grading.MAX_PROGRAM_BYTES:
            return None
        fd = os.open(PROGRAM, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as fh:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                return None
            program = fh.read(grading.MAX_PROGRAM_BYTES + 1)
    except FileNotFoundError:
        return None
    except OSError:
        _fault("Cannot inspect or read the submission")
    return program if len(program) <= grading.MAX_PROGRAM_BYTES else None


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def _run_season(worker, stage, digests):
    """Result of one run: parsed table, or None when the season has no valid file.

    Raises _Fault for everything that goes wrong before the driver has recorded the
    start of the program, and for an input/output error the driver reports after it.
    """
    try:
        result = worker.run(SCRIPT + " " + " ".join(digests), files=[PROGRAM, stage], timeout_sec=TIME_LIMIT + 30)
    except WorkerError as exc:
        if exc.__cause__ is not None:
            raise _Fault("Sandbox copy failed") from exc
        # The whole run was stopped for time. The driver stops the program itself after
        # TIME_LIMIT seconds, so this happens only when the driver did not get that far
        # or was held up; its standard error tells whether the program had started.
        if "RUN" not in exc.stderr.split("\n"):
            raise _Fault("The run was stopped before the program had been started") from exc
        return None
    except WorkerSetupError as exc:
        raise _Fault("Sandbox isolation failed") from exc
    except OSError as exc:
        raise _Fault("Sandbox setup failed") from exc
    out = result.stdout
    if not out.startswith(b"READY\n"):
        raise _Fault("Cannot confirm interpreter startup")
    lines = out[len(b"READY\n"):].split(b"\n", 3)
    if lines[0] == b"REJECTED":
        return None
    if lines[0] != b"RUN":
        raise _Fault(NOT_STARTED.get(lines[0], "The driver ended before the program had been started"))
    if result.returncode != 0 or len(lines) < 3:
        return None  # the driver was killed while the program ran
    if lines[2] in (b"READERROR", b"STORAGE"):
        raise _Fault("Read failed")
    if lines[1] != b"EXIT 0" or not lines[2].startswith(b"DATA ") or len(lines) != 4:
        return None
    try:
        size = int(lines[2][5:])
    except ValueError:
        return None
    if size != len(lines[3]):
        return None
    return grading.parse_result(lines[3])


@pytest.fixture(scope="module")
def results(sealed):
    """One parsed result per held-out season, or None when no program was submitted.

    Several seasons run at a time (_workers), each in its own sandbox user and working
    directory. Once MAX_FAILED_SEASONS seasons have gone without a valid file no
    further season is started, and every season after the one that reached that
    number counts as not run, so the outcome does not depend on which run ended first.
    """
    population, digests = sealed
    program = _submitted()
    if program is None:
        return None
    workers = _workers()
    slots = queue.SimpleQueue()
    try:
        frame_bytes = Path(POPULATION, "frame_blocks.csv").read_bytes()
        if STAGE_ROOT.exists():
            shutil.rmtree(STAGE_ROOT)
        for k in range(workers):
            stage = STAGE_ROOT / str(k) / "season"
            stage.mkdir(parents=True)
            (stage / "frame_blocks.csv").write_bytes(frame_bytes)
            slots.put(stage)
    except OSError as exc:
        _fault(f"Cannot stage seasons: {exc!r}")
    fixed = (_sha256(program), _sha256(frame_bytes))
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
                parsed = _run_season(worker, stage, fixed + (_sha256(sample_bytes), _sha256(trees_bytes)))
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
