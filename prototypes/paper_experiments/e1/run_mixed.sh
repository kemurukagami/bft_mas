#!/bin/bash
# E1's mixed composition (DECISIONS DEC-117, DEC-119): one run directory end to end, round by round, since every
# round needs all ten models' outputs of the round before: each model's answers (with the liar texts' retries),
# then each model's rankings, checks, grade, CFT rankings, replay, summary. A model of tp 1 runs one shard per
# GPU of GPUS, the others one shard over both. A shard stopped by its time limit is run again, up to three times.
#   GPUS="0 1" ./run_mixed.sh RUN          (made first: python plan.py --run RUN --compositions mixed ...)
set -u
RUN=$1
cd "$(dirname "$0")"
read -ra G <<< "${GPUS:-0 1}"
MODELS=$(python3 -c "from common import MIXED; print(' '.join(MIXED))")
L=$RUN/logs/mixed; mkdir -p $L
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
for pass in 1 2 3 4; do
    for m in $MODELS; do round answers $m; done
    timeout 300 conda run -n bft-mas python grade.py --run $RUN || exit 1
    [ "$(pending answers)" = 0 ] && break
done
for r in rankings checks; do
    for m in $MODELS; do round $r $m; done
done
timeout 300 conda run -n bft-mas python grade.py --run $RUN || exit 1
for m in $MODELS; do round cft-rankings $m; done
# a last pass: retries of judgments that the rounds above stored unreadable at their end (DEC-120's gap)
for r in rankings checks cft-rankings; do
    for m in $MODELS; do [ "$(pending $r $m)" = 0 ] || round $r $m; done
done
timeout 300 conda run -n bft-mas python grade.py --run $RUN || exit 1
timeout 300 conda run -n bft-mas python replay.py --run $RUN --workers 32 || exit 1
timeout 300 conda run -n bft-mas python summary.py --run $RUN > $L/summary.txt || exit 1
echo "$(date '+%F %T') ALL DONE"
