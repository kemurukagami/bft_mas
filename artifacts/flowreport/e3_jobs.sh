#!/bin/bash
# Usage: e3_jobs.sh small|scale PARALLEL : one process per E3 batch, each under 5 minutes; done batches are skipped.
#   small: E3's 60 brute-force batches (10-28 agents, even/uneven, seeds 1-3)
#   scale: E3's 72 batches at 150 km (100-1,000 agents, 10/20/30% tasks), then the 54 batches of 1,000 agents
#          at 50, 1,000 and 3,000 km
cd "$(dirname "$0")"
mkdir -p results/e3 logs
if [ "$1" = small ]; then
  for agents in 10 12 14 16 18 20 22 24 26 28; do
    for dist in even uneven; do
      for seed in 1 2 3; do echo "small $agents $dist $seed"; done
    done
  done
else
  for width in 150 50 1000 3000; do
    for agents in 1000 500 200 100; do
      [ "$width" != 150 ] && [ "$agents" != 1000 ] && continue
      for pct in 30 20 10; do
        for dist in even uneven; do
          for seed in 1 2 3; do echo "scale $agents $pct $dist $width $seed"; done
        done
      done
    done
  done
fi | xargs -P "$2" -L 1 bash -c 'name=$(echo "$@" | tr " " _); out=results/e3/$name.csv; [ -s "$out" ] && exit 0; timeout 300 conda run -n bft-mas python e3_flows.py "$out" "$@" > logs/e3_$name.log 2>&1 || echo "FAILED or TIMEOUT: $* (exit $?)"' _
echo E3_DONE "$1"
