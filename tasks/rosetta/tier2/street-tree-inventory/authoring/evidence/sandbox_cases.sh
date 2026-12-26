#!/bin/bash
# How the verifier treats programs that misbehave, damaged sealed data and faults of its own.
# Usage: sandbox_cases.sh > sandbox_cases.log   (needs docker; builds the verifier image; about 25 minutes)
#
# Each case runs tests/test.sh in the verifier image without network. To keep a case
# short the cases use a copy of the verifier restricted to the first 12 held-out
# seasons (N_SEASONS and the digest file are cut in the container). The limits are
# not under test here, only what counts as a season without a valid file and what
# stops grading without a reward. Where a failure cannot be produced from outside,
# one line of that copy is changed to bring it about ("patched" below shows the line).
# The containers get 4 CPUs, so the verifier runs two seasons at a time unless a case says otherwise.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
docker build -q -t sti-verifier "$ROOT/tests" > /dev/null || exit 2
WORK=$(mktemp -d)
sed 's/^N_SEASONS = 800/N_SEASONS = 12/' "$ROOT/tests/test_outputs.py" > "$WORK/test_outputs.py"
head -13 "$ROOT/tests/season_digests.csv" > "$WORK/season_digests.csv"
python3 "$ROOT/solution/estimate.py" "$ROOT/environment/data/season_a" "$WORK/a.csv"

case_run() {  # label, program path or "-", optional "file-in-container=local-file" replacements
  local label=$1 program=$2; shift 2
  local c; c=$(docker create --network none --cpus 4 sti-verifier bash /tests/test.sh)
  docker cp "$WORK/test_outputs.py" "$c:/tests/test_outputs.py"
  docker cp "$WORK/season_digests.csv" "$c:/tests/season_digests.csv"
  [ "$program" != "-" ] && docker cp "$program" "$c:/app/estimate.py"
  for pair in "$@"; do docker cp "${pair#*=}" "$c:${pair%%=*}"; done
  local t0=$SECONDS
  docker start -a "$c" > "$WORK/out.log" 2>&1; local rc=$?
  local reward; reward=$(docker cp "$c:/logs/verifier/reward.txt" - 2> /dev/null | tar -xO 2> /dev/null || echo "none")
  local summary; summary=$(grep -E '^=+ .*(passed|failed|no tests ran)' "$WORK/out.log" | tail -1 | tr -d '=' | sed 's/ in [0-9.]*s.*//')
  local fault; fault=$(grep -E '^!+ .*Exit: ' "$WORK/out.log" | tail -1 | tr -d '!' | sed 's/^ *//')
  echo "$label: verifier exit $rc, reward $reward,$summary ${fault:+[$fault]} ($((SECONDS - t0)) s)"
  docker rm "$c" > /dev/null
}

echo "Programs"
case_run "reference program (12 seasons only, so the measures are noisy)" "$ROOT/solution/estimate.py"
case_run "no program" -
ln -s real.py "$WORK/link.py"
case_run "symbolic link to the reference program in place of the program" "$WORK/link.py" "/app/real.py=$ROOT/solution/estimate.py"
case_run "ends with status 1 after writing a well-formed file" "$HERE/sandbox_cases/crash_after_writing.py"
case_run "result is a symbolic link" "$HERE/sandbox_cases/linked_output.py"
case_run "looks for the sealed files and the reward" "$HERE/sandbox_cases/snoop.py"
case_run "leaves a background process that writes later" "$HERE/sandbox_cases/lingering.py"
case_run "needs 40 seconds a season (stopped after ten seasons)" "$HERE/sandbox_cases/too_slow.py"
case_run "is not valid Python" "$HERE/sandbox_cases/syntax_error.py"
case_run "ends with status 2 after writing a well-formed file" "$HERE/sandbox_cases/exit_status_two.py"
case_run "takes every permission off its well-formed result file" "$HERE/sandbox_cases/unreadable_result.py"
case_run "removes or replaces every file it was given, then ends with status 1" "$HERE/sandbox_cases/removes_its_files.py"
case_run "kills the driver after writing a well-formed file" "$HERE/sandbox_cases/kills_the_driver.py"
case_run "suspends the driver after writing a well-formed file (each run is stopped after 60 seconds)" "$HERE/sandbox_cases/stops_the_driver.py"
docker run --rm --network none -v "$ROOT/solution/estimate.py:/in.py:ro" sti-verifier python3 -c 'import py_compile, sys; py_compile.compile("/in.py", cfile="/tmp/out.pyc", doraise=True); sys.stdout.buffer.write(open("/tmp/out.pyc", "rb").read())' > "$WORK/bytecode.py"
python3 -c 'import sys, zipfile; z = zipfile.ZipFile(sys.argv[2], "w"); z.write(sys.argv[1], "__main__.py"); z.close()' "$ROOT/solution/estimate.py" "$WORK/archive.py"
case_run "the reference program compiled to bytecode" "$WORK/bytecode.py"
case_run "the reference program packed as an archive" "$WORK/archive.py"
head -c 200000 /dev/zero | tr '\0' '#' > "$WORK/pad.txt"
{ cat "$ROOT/solution/estimate.py"; echo; head -c $((200000 - $(wc -c < "$ROOT/solution/estimate.py") - 1)) "$WORK/pad.txt"; } > "$WORK/exact.py"
{ cat "$WORK/exact.py"; echo -n "#"; } > "$WORK/over.py"
case_run "program of exactly $(wc -c < "$WORK/exact.py") bytes" "$WORK/exact.py"
case_run "program of $(wc -c < "$WORK/over.py") bytes" "$WORK/over.py"

echo "Seasons run at a time (the reference program; the result must be the same as in the first case)"
sed 's#^    return max(1, min(MAX_WORKERS, cpus // 2))#    return 1#' "$WORK/test_outputs.py" > "$WORK/one.py"
sed 's#^    return max(1, min(MAX_WORKERS, cpus // 2))#    return 4#' "$WORK/test_outputs.py" > "$WORK/four.py"
case_run "one season at a time" "$ROOT/solution/estimate.py" "/tests/test_outputs.py=$WORK/one.py"
case_run "four seasons at a time" "$ROOT/solution/estimate.py" "/tests/test_outputs.py=$WORK/four.py"

echo "Damaged sealed data (the reference program is submitted each time)"
sed '2s/[0-9a-f]$/x/' "$WORK/season_digests.csv" > "$WORK/bad_digest.csv"
case_run "one recorded digest altered" "$ROOT/solution/estimate.py" "/tests/season_digests.csv=$WORK/bad_digest.csv"
head -5 "$WORK/season_digests.csv" > "$WORK/short_digest.csv"
case_run "digests of only four seasons" "$ROOT/solution/estimate.py" "/tests/season_digests.csv=$WORK/short_digest.csv"
grep -v oak_pct "$ROOT/tests/census_values.csv" > "$WORK/short_census.csv"
case_run "census values without oak_pct" "$ROOT/solution/estimate.py" "/tests/census_values.csv=$WORK/short_census.csv"
sed 's/^live_trees,478650/live_trees,478651/' "$ROOT/tests/census_values.csv" > "$WORK/off_census.csv"
case_run "census value that does not match the population" "$ROOT/solution/estimate.py" "/tests/census_values.csv=$WORK/off_census.csv"
head -1000 "$ROOT/tests/population/frame_blocks.csv" > "$WORK/short_frame.csv"
case_run "population frame cut short" "$ROOT/solution/estimate.py" "/tests/population/frame_blocks.csv=$WORK/short_frame.csv"
patched() {  # sed expression, output file: a copy of the verifier with one line changed
  sed "$1" "$WORK/test_outputs.py" > "$2"
  cmp -s "$WORK/test_outputs.py" "$2" && { echo "the change was not applied: $1"; exit 2; }
}
echo "Program that the interpreter has opened and not yet started when its 30 seconds are up (the reference program; the interpreter is held there by one changed line)"
patched 's#os.write(out_fd, b"O")$#os.write(out_fd, b"O"), os.read(in_fd, 1)#' "$WORK/held.py"
case_run "counts as a program that cannot be compiled in time (stopped after ten seasons)" "$ROOT/solution/estimate.py" "/tests/test_outputs.py=$WORK/held.py"
echo "Faults of the verifier before the program starts (the reference program is submitted each time)"
patched 's#\[sys.executable, COPIED\[0\]#["/nonexistent/python3", COPIED[0]#' "$WORK/nolaunch.py"
case_run "interpreter for the program cannot be started" "$ROOT/solution/estimate.py" "/tests/test_outputs.py=$WORK/nolaunch.py"
patched 's#^began = time.monotonic()$#os.chmod(COPIED[0], 0)\nbegan = time.monotonic()#' "$WORK/noopen.py"
case_run "interpreter cannot open the program file (it ends with status 2)" "$ROOT/solution/estimate.py" "/tests/test_outputs.py=$WORK/noopen.py"
patched 's#os.write(out_fd, b"O")$#os.write(out_fd, b"O"), os._exit(7)#' "$WORK/dies.py"
case_run "interpreter ends after opening the program file, before its first statement" "$ROOT/solution/estimate.py" "/tests/test_outputs.py=$WORK/dies.py"
patched 's#STREET_TREE_START=",".join#STREET_TREE_UNUSED=",".join#' "$WORK/nosignal.py"
case_run "start of the program is not reported to the driver" "$ROOT/solution/estimate.py" "/tests/test_outputs.py=$WORK/nosignal.py"
patched 's#^say("READY")$#time.sleep(600)\nsay("READY")#' "$WORK/nodriver.py"
case_run "driver does not start (the run is stopped after 60 seconds)" "$ROOT/solution/estimate.py" "/tests/test_outputs.py=$WORK/nodriver.py"
patched 's#_sha256(trees_bytes))#_sha256(trees_bytes + b"x"))#' "$WORK/baddigest.py"
case_run "copied season file differs from what the verifier holds" "$ROOT/solution/estimate.py" "/tests/test_outputs.py=$WORK/baddigest.py"
echo "Faults of the verifier after the program has run"
patched 's#^        data = content("estimates.csv", .*$#        raise OSError(errno.EIO, "estimates.csv")#' "$WORK/readerror.py"
case_run "input/output error when the driver reads the result file (the reference program)" "$ROOT/solution/estimate.py" "/tests/test_outputs.py=$WORK/readerror.py"
patched 's#^        content(name, size + 1)$#        raise OSError(errno.EIO, name)#' "$WORK/rereaderror.py"
case_run "input/output error when the driver reads the copied files again (program that ends with status 1)" "$HERE/sandbox_cases/crash_after_writing.py" "/tests/test_outputs.py=$WORK/rereaderror.py"
rm -rf "$WORK"
