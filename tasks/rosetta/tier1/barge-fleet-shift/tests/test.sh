#!/bin/bash
# Reward 1 when every check passes, 0 when the submission is wrong or missing.
# If the checks themselves cannot run, stop and leave no reward.
set -eu
REWARD=/logs/verifier/reward.txt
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
python3 -I -m pytest --rootdir=/tests -p no:cacheprovider --ctrf /logs/verifier/ctrf.json /tests/test_outputs.py -rA || status=$?
if [ "$status" -gt 1 ]; then exit "$status"; fi
python3 -I /tests/decide.py "$status" /logs/verifier/ctrf.json /tests/expected_tests.json "$REWARD"
