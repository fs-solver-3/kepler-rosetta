#!/bin/bash
# Grade /app/estimate.py by running it on the held-out seasons. Runs as root from /, never from /app.
# Reward 1: all thirty-two checks pass. Reward 0: wrong, missing or failing program.
# No reward: the verifier itself failed (bad sealed data, sandbox or storage fault, bad report).
set -eu
cd /
REWARD=/logs/verifier/reward.txt
mkdir -p /logs
[ ! -L /logs ] && [ "$(stat -c %u /logs)" = 0 ] || exit 1
chmod go-w /logs
mkdir -p /logs/verifier
[ ! -L /logs/verifier ] && [ "$(stat -c %u /logs/verifier)" = 0 ] || exit 1
chmod 700 /logs/verifier
[ ! -L /tests ] && [ "$(stat -c %u /tests)" = 0 ] || exit 1
chmod 700 /tests
for output in /logs/verifier/ctrf.json /logs/verifier/reward.txt /logs/verifier/reward.json; do
    [ ! -e "$output" ] && [ ! -L "$output" ] || exit 1
done
# The sandbox library imports a client that would otherwise try to fetch a price table; grading is offline.
export LITELLM_LOCAL_MODEL_COST_MAP=True
status=0
python3 -I -m pytest --rootdir=/tests -p no:cacheprovider --ctrf /logs/verifier/ctrf.json /tests/test_outputs.py -rA || status=$?
if [ "$status" -gt 1 ]; then exit "$status"; fi  # verifier error: no reward
python3 -I /tests/write_reward.py "$status" /logs/verifier/ctrf.json "$REWARD"
