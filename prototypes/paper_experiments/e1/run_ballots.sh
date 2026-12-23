#!/bin/bash
# DEC-157's two rounds (approvals, tied rankings) on a mixed run whose answers, rankings and grades are done
# (DECISIONS DEC-158): each model's approvals, then each model's tied rankings, a last pass for ballots stored
# unreadable at a round's end, then ballot_rules.py. A model of tp 1 runs one shard per GPU of GPUS, the others
# one shard over both; a shard stopped by its time limit is run again, up to three times (as run_mixed.sh).
#   GPUS="0 1" ./run_ballots.sh RUN        (the run's plan.json has "ballots": true)
set -u
RUN=$1
cd "$(dirname "$0")"
read -ra G <<< "${GPUS:-0 1}"
MODELS=$(python3 -c "from common import MIXED; print(' '.join(MIXED))")
L=$RUN/logs/ballots; mkdir -p $L
export E1_BUDGET=3600
pending() { conda run -n bft-mas python -c "
import sys; sys.path.insert(0,'.')
from jobs import Run
print(len(Run('$RUN').pending('$1', *sys.argv[1:])))" ${2:-}; }
round() {   # round model: its shards, tried up to three times
    local tp pairs pids codes
    tp=$(python3 -c "from common import MODELS; print(MODELS['$2']['tp'])")
    [ "$tp" = 1 ] && pairs=("${G[@]}") || pairs=("$(IFS=,; echo "${G[*]}")")
    for try in 1 2 3; do
        pids=()
        for i in "${!pairs[@]}"; do
            ./v100.sh shard $RUN $1 ${pairs[$i]} $2 $i ${#pairs[@]} >> $L/$1-$2-$i.log 2>&1 & pids+=($!)
        done
        codes=""; for p in "${pids[@]}"; do wait $p; codes="$codes $?"; done
        echo "$(date '+%F %T') $1 $2:$codes (try $try)"
        [ -z "$(echo $codes | tr -d ' 0')" ] && return 0
    done
    echo "round $1 $2 failed:$codes"; exit 1
}
[ "$(python3 -c "import json; print(json.load(open('$RUN/plan.json')).get('ballots', False))")" = True ] \
    || { echo "$RUN/plan.json has no \"ballots\": true"; exit 2; }
for r in approvals tied-rankings; do
    for m in $MODELS; do round $r $m; done
done
for r in approvals tied-rankings; do
    for m in $MODELS; do [ "$(pending $r $m)" = 0 ] || round $r $m; done
done
timeout 300 conda run -n bft-mas python ballot_rules.py --run $RUN --workers 16 > $L/ballot_rules.txt 2>&1 || exit 1
echo "$(date '+%F %T') ALL DONE"
