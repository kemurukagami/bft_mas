#!/bin/bash
# The 16-agent edge cases (tier S) of jobs_avg.sh's phase 6, started early beside phase 1: they report cost only, not
# time, so the extra load does not change their results. Same file names, so phase 6 skips what is done here.
set -u
W=$(cd "$(dirname "$0")/../.." && pwd)
F=$W/artifacts/flowreport
R=$F/results/avg
PY="conda run --no-capture-output -n bft-mas python"
export W F R PY
log() { echo "$(date +%H:%M:%S) $*" >> $F/logs/avg/progress.log; }
run() {
  name=$1; shift
  out=$(echo "$*" | grep -o "$R/[^ ]*" | head -1)
  [ -n "$out" ] && [ -s "$out" ] && return 0
  timeout 300 "$@" > $F/logs/avg/$name.log 2>&1 || echo "$(date +%H:%M:%S) FAILED or TIMEOUT ($?): $name" >> $F/logs/avg/progress.log
}
export -f run log
log "early: edge cases tier S, two at a time"
cd $F
S_CASES="budget None|messages 0|messages 10|messages 100|messages 1000|deadline 1.1|deadline 1.15|budget 1.5|budget 2.0|budget 3.0|modes 1.0|modes 0.5|modes 0.25|capacity 0.9|capacity 1.0|fault 1|fault 3|skills 0.4|geography two|ties 0|capacity 1.05|deadline 1.0|deadline 1.05|budget 1.0"
echo "$S_CASES" | tr "|" "\n" | while read fam lev; do for seed in $(seq 1 20); do echo "$fam $lev $seed"; done; done \
  | xargs -P 2 -I CASE bash -c 'n=$(echo CASE | tr " " _); run edgeS_$n $PY $F/edge_avg.py $R/edge/S_$n.jsonl S CASE'
log "early: edge cases tier S done"
