#!/bin/bash
# Rerun every experiment behind the report's graphs under the average-case cost model (DECISIONS DEC-102, DEC-103).
# Each program run is one batch (or one small group), under `timeout 300` (CLAUDE.md); failures are logged, not retried.
# Phases: E3 scaling (510 batches, X28), E3 brute force (60), E2 plans (50, X29), merge, Flow on E3 and E2, edge cases.
set -u
W=$(cd "$(dirname "$0")/../.." && pwd)
F=$W/artifacts/flowreport
P=$W/prototypes/paper_experiments
R=$F/results/avg
PY="conda run --no-capture-output -n bft-mas python"
mkdir -p $R/e3t $R/brute $R/e2plans $R/e3 $R/e2 $R/edge $F/logs/avg
export W F P R PY
log() { echo "$(date +%H:%M:%S) $*" >> $F/logs/avg/progress.log; }
run() {   # NAME COMMAND...: one program run, skipped when its output exists
  name=$1; shift
  out=$(echo "$*" | grep -o "$R/[^ ]*" | head -1)
  [ -n "$out" ] && [ -s "$out" ] && return 0
  timeout 300 "$@" > $F/logs/avg/$name.log 2>&1 || echo "$(date +%H:%M:%S) FAILED or TIMEOUT ($?): $name" >> $F/logs/avg/progress.log
}
export -f run log

log "phase 1: E3 scaling, 510 batches, two at a time"
{
  for seed in 1 2 3 4 5; do
    for agents in 2000 1500 1000 900 800 700 600 500 400 300 250 200 150 100; do
      for pct in 30 20 10; do for dist in even uneven; do echo "$agents,$pct,$dist,150,$seed"; done; done
    done
  done
  for seed in 1 2 3; do for width in 50 100 300 1000 3000; do
    for pct in 30 20 10; do for dist in even uneven; do echo "1000,$pct,$dist,$width,$seed"; done; done
  done; done
} | xargs -P 2 -I CASE bash -c 'n=$(echo CASE | tr , _); run e3t_$n $PY $P/e3_scaling.py $R/e3t/$n.csv CASE'
log "phase 2: E3 brute force, 60 batches"
{
  for agents in 10 12 14 16 18 20 22 24 26 28; do for dist in even uneven; do for seed in 1 2 3; do
    echo "$agents,20,$dist,150,$seed"; done; done; done
} | xargs -P 2 -I CASE bash -c 'n=$(echo CASE | tr , _); run brute_$n $PY $P/e3_brute.py $R/brute/$n.csv CASE'
log "phase 3: E2 plans, 50 batches (1,000 agents and 500 tasks alone)"
for seed in 1 2 3 4 5; do run e2plans_1000_500_$seed $PY $P/e2_plans.py $R/e2plans/1000_500_$seed.csv 1000,500,$seed; done
{
  for seed in 1 2 3 4 5; do
    for case in 1000,250 1000,100 1000,50 500,250 500,100 500,50 200,100 200,50 100,50; do echo "$case,$seed"; done
  done
} | xargs -P 2 -I CASE bash -c 'n=$(echo CASE | tr , _); run e2plans_$n $PY $P/e2_plans.py $R/e2plans/$n.csv CASE'
log "phase 4: merge"
$PY $F/merge_avg.py $P/results/avg_e3_more.csv "$R/e3t/*.csv" width_km,agents,task_percent,distribution,seed >> $F/logs/avg/progress.log 2>&1
$PY $F/merge_avg.py $P/results/avg_e3_brute.csv "$R/brute/*.csv" agents,distribution,seed >> $F/logs/avg/progress.log 2>&1
$PY $F/merge_avg.py $P/results/avg_e2_plans.csv "$R/e2plans/*.csv" agents,tasks,seed,message_factor >> $F/logs/avg/progress.log 2>&1
log "phase 5: Flow on E3 (200 small, 288 scale) and E2 (150), two at a time"
{
  for seed in 1 2 3 4 5 6 7 8 9 10; do for agents in 10 12 14 16 18 20 22 24 26 28; do for dist in even uneven; do
    echo "small $agents $dist $seed"; done; done; done
  for seed in 1 2 3; do
    for agents in 1000 900 800 700 600 500 400 300 200 150 100; do for pct in 30 20 10; do for dist in even uneven; do
      echo "scale $agents $pct $dist 150 $seed"; done; done; done
    for width in 50 100 300 1000 3000; do for pct in 30 20 10; do for dist in even uneven; do
      echo "scale 1000 $pct $dist $width $seed"; done; done; done
  done
} | xargs -P 2 -I CASE bash -c 'n=$(echo CASE | tr " " _); run flow_$n $PY $F/e3_flows.py $R/e3/$n.csv CASE'
{
  for seed in 1 2 3 4 5; do
    for case in "1000 500" "1000 250" "1000 100" "1000 50" "500 250" "500 100" "500 50" "200 100" "200 50" "100 50"; do
      for factor in 1 10 100; do echo "$case $seed $factor"; done
    done
  done
} | xargs -P 2 -I CASE bash -c 'n=$(echo CASE | tr " " _); run e2flow_$n $PY $F/e2_flows.py $R/e2/$n.csv CASE'
log "phase 6: edge cases"
cd $F
S_CASES="budget None|messages 0|messages 10|messages 100|messages 1000|deadline 1.1|deadline 1.15|budget 1.5|budget 2.0|budget 3.0|modes 1.0|modes 0.5|modes 0.25|capacity 0.9|capacity 1.0|fault 1|fault 3|skills 0.4|geography two|ties 0|capacity 1.05|deadline 1.0|deadline 1.05|budget 1.0"
echo "$S_CASES" | tr "|" "\n" | while read fam lev; do for seed in $(seq 1 20); do echo "$fam $lev $seed"; done; done \
  | xargs -P 3 -I CASE bash -c 'n=$(echo CASE | tr " " _); run edgeS_$n $PY $F/edge_avg.py $R/edge/S_$n.jsonl S CASE'
M_CASES="budget None|messages 0|messages 10|messages 100|messages 1000|deadline 1.05|deadline 1.1|budget 5.0|modes 0.5|modes 0.25|capacity 0.95|capacity 1.0|fault 3|skills 0.3|geography even|ties 0"
echo "$M_CASES" | tr "|" "\n" | while read fam lev; do for seed in 1 2 3; do echo "$fam $lev $seed"; done; done \
  | xargs -P 3 -I CASE bash -c 'n=$(echo CASE | tr " " _); run edgeM_$n $PY $F/edge_avg.py $R/edge/M_$n.jsonl M CASE'
for c in "capacity 1.05 1" "deadline 1.0 1"; do n=$(echo $c | tr " " _); run edgeM_$n $PY $F/edge_avg.py $R/edge/M_$n.jsonl M $c; done
L_CASES="deadline 1.1|deadline 2.0|budget None|modes 0.5|capacity 0.95|messages 100|fault 2|skills 0.4|geography one|ties 0"
echo "$L_CASES" | tr "|" "\n" | while read fam lev; do echo "$fam $lev 1"; done \
  | xargs -P 2 -I CASE bash -c 'n=$(echo CASE | tr " " _); run edgeL_$n $PY $F/edge_avg.py $R/edge/L_$n.jsonl L CASE'
log "ALL_DONE"
