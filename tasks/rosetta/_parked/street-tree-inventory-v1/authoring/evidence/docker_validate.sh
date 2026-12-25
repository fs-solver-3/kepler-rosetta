#!/bin/bash
# Stand-in for the Harbor runs, using the two task images only.
# For the oracle, the nop and each control: run /solution/solve.sh in the agent
# image with that directory mounted read-only at /solution, copy out only the
# files listed in artifacts, then run tests/test.sh in the verifier image with
# no network and print the reward.
# Usage: docker_validate.sh   (from anywhere; needs docker)
set -u
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
docker build -q -t sti-env "$ROOT/environment" > /dev/null || exit 2
docker build -q -t sti-tests "$ROOT/tests" > /dev/null || exit 2
trial() {  # label, solution dir or "-" for nop
  local art; art=$(mktemp -d)
  if [ "$2" != "-" ]; then
    local id; id=$(docker create --cpus 2 --memory 4g --network none -v "$2":/solution:ro sti-env bash /solution/solve.sh)
    docker start -a "$id" > "$art/solve.log" 2>&1; local rc=$?
    for f in METHODS.md estimates.csv; do docker cp "$id:/app/$f" "$art/$f" 2> /dev/null; done
    docker rm "$id" > /dev/null
    echo "$1: solve.sh exit $rc, artifacts: $(cd "$art" && ls | grep -v solve.log | tr '\n' ' ')"
  fi
  local v; v=$(docker create --network none sti-tests bash /tests/test.sh)
  for f in METHODS.md estimates.csv; do [ -f "$art/$f" ] && docker cp "$art/$f" "$v:/app/$f"; done
  docker start -a "$v" > "$art/verifier.log" 2>&1; local vrc=$?
  local reward; reward=$(docker cp "$v:/logs/verifier/reward.txt" - 2> /dev/null | tar -xO 2> /dev/null || echo "none")
  docker rm "$v" > /dev/null
  echo "$1: verifier exit $vrc, reward $reward, $(grep -E '^(=+ )?[0-9]+ (passed|failed)' "$art/verifier.log" | tail -1 | tr -d '=')"
  rm -rf "$art"
}
trial oracle "$ROOT/solution"
trial nop -
for c in shortcut near-copy perturbed published-answer; do trial "control $c" "$ROOT/solution/controls/$c"; done
