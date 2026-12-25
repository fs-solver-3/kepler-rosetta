#!/bin/bash
# grade.sh <estimates.csv>  -> reward and failed checks, using the verifier image
v=$(docker create --network none "${2:-sti-tests}" bash /tests/test.sh)
[ -f "$1" ] && docker cp "$1" "$v:/app/estimates.csv"
docker start -a "$v" > "${TMPDIR:-/tmp}/last_verifier.log" 2>&1
echo "reward $(docker cp "$v:/logs/verifier/reward.txt" - 2>/dev/null | tar -xO 2>/dev/null || echo none)"
grep '^FAILED' "${TMPDIR:-/tmp}/last_verifier.log" | sed 's/.*::test_//' | cut -c1-90
docker rm "$v" > /dev/null
