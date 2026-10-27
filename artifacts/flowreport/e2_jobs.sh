#!/bin/bash
# Usage: e2_jobs.sh PARALLEL : one process per (agents, tasks, seed, factor) of E2's grid, each under 5 minutes.
# A job whose output file already exists is skipped, so the script can be rerun after a failure.
cd "$(dirname "$0")"
mkdir -p results/e2 logs
for case in "1000 500" "1000 250" "1000 100" "1000 50" "500 250" "500 100" "500 50" "200 100" "200 50" "100 50"; do
  for seed in 1 2 3 4 5; do
    for factor in 1 10 100; do
      echo "$case $seed $factor"
    done
  done
done | xargs -P "$1" -L 1 bash -c 'out=results/e2/$0_$1_$2_$3.csv; [ -s "$out" ] && exit 0; timeout 300 conda run -n bft-mas python e2_flows.py "$out" $0 $1 $2 $3 > logs/e2_$0_$1_$2_$3.log 2>&1 || echo "FAILED or TIMEOUT: $0 $1 $2 $3 (exit $?)"'
echo E2_ALL_DONE
