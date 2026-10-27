#!/bin/bash
# Usage: jobs_fig1.sh PARALLEL : today's planner alone (the recorded E3 script, e3_scaling.py, unchanged) on more
# batch sizes and seeds, one process per batch (each under 5 minutes); batches already written are skipped.
#   (a) 150 km: 100-2,000 agents (14 sizes) x tasks 10/20/30% x even/uneven x seeds 1-5   = 420 batches
#   (b) 1,000 agents at 50, 100, 300, 1,000 and 3,000 km x tasks x cities x seeds 1-3       =  90 batches
cd "$(dirname "$0")"
mkdir -p results/e3t logs
{
  for seed in 1 2 3 4 5; do
    for agents in 2000 1500 1000 900 800 700 600 500 400 300 250 200 150 100; do
      for pct in 30 20 10; do
        for dist in even uneven; do echo "$agents,$pct,$dist,150,$seed"; done
      done
    done
  done
  for seed in 1 2 3; do
    for width in 50 100 300 1000 3000; do
      for pct in 30 20 10; do
        for dist in even uneven; do echo "1000,$pct,$dist,$width,$seed"; done
      done
    done
  done
} | xargs -P "$1" -I CASE bash -c 'name=$(echo CASE | tr , _); out=results/e3t/$name.csv; [ -s "$out" ] && exit 0; timeout 300 conda run -n bft-mas python /path/to/bft_mas/prototypes/paper_experiments/e3_scaling.py "$out" CASE > logs/e3t_$name.log 2>&1 || echo "FAILED or TIMEOUT: CASE (exit $?)"'
echo FIG1_DONE
