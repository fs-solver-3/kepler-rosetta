#!/bin/bash
# Grade /app/estimates.csv. Runs as root from /, never from /app.
# Reward 1: all fourteen checks pass. Reward 0: wrong, missing or malformed result.
# No reward: the verifier itself failed (bad population key, storage error, bad report).
set -eu
cd /
REWARD=/logs/verifier/reward.txt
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
if [ "$status" -gt 1 ]; then exit "$status"; fi  # verifier error: no reward
python3 -I /tests/write_reward.py "$status" /logs/verifier/ctrf.json "$REWARD"
