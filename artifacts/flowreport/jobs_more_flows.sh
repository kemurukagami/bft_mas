#!/bin/bash
# Usage: jobs_more_flows.sh PARALLEL : every method (e3_flows.py) on more E3 batches; one process per batch, each
# under 5 minutes; batches already written are skipped.
#   scale, 150 km: 150, 300, 400, 600, 700, 800, 900 agents x tasks x cities x seeds 1-3 (100/200/500/1,000 exist)
#   scale, 1,000 agents at 100 and 300 km x tasks x cities x seeds 1-3
#   small: 10-28 agents x even/uneven x seeds 4-10 (seeds 1-3 exist)
cd "$(dirname "$0")"
mkdir -p results/e3 logs
{
  for agents in 900 800 700 600 400 300 150; do
    for pct in 30 20 10; do
      for dist in even uneven; do
        for seed in 1 2 3; do echo "scale $agents $pct $dist 150 $seed"; done
      done
    done
  done
  for width in 100 300; do
    for pct in 30 20 10; do
      for dist in even uneven; do
        for seed in 1 2 3; do echo "scale 1000 $pct $dist $width $seed"; done
      done
    done
  done
  for seed in 4 5 6 7 8 9 10; do
    for agents in 10 12 14 16 18 20 22 24 26 28; do
      for dist in even uneven; do echo "small $agents $dist $seed"; done
    done
  done
} | xargs -P "$1" -L 1 bash -c 'name=$(echo "$@" | tr " " _); out=results/e3/$name.csv; [ -s "$out" ] && exit 0; timeout 300 conda run -n bft-mas python e3_flows.py "$out" "$@" > logs/e3_$name.log 2>&1 || echo "FAILED or TIMEOUT: $* (exit $?)"' _
echo MORE_FLOWS_DONE
