#!/bin/bash
# Usage: e3_jobs_rev.sh PARALLEL : E3's scaling batches in the reverse order of e3_jobs.sh, so a second runner can
# start from the other end; batches already written are skipped (where the two meet, one batch may run twice;
# report_figs.read keeps the first row of each method).
cd "$(dirname "$0")"
mkdir -p results/e3 logs
for width in 150 50 1000 3000; do
  for agents in 1000 500 200 100; do
    [ "$width" != 150 ] && [ "$agents" != 1000 ] && continue
    for pct in 30 20 10; do
      for dist in even uneven; do
        for seed in 1 2 3; do echo "scale $agents $pct $dist $width $seed"; done
      done
    done
  done
done | tac | xargs -P "$1" -L 1 bash -c 'name=$(echo "$@" | tr " " _); out=results/e3/$name.csv; [ -s "$out" ] && exit 0; timeout 300 conda run -n bft-mas python e3_flows.py "$out" "$@" > logs/e3r_$name.log 2>&1 || echo "FAILED or TIMEOUT: $* (exit $?)"' _
echo E3_REV_DONE
