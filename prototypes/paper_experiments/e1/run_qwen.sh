#!/bin/bash
# E1 for a same-model run (DECISIONS DEC-107 to DEC-112; DESIGN X30), one run directory end to
# end on this machine's V100s, one shard of MODEL (default qwen2.5-7b) per GPU set: answers with the liar
# texts' retries, rankings, checks, grade, CFT rankings, replay, summary.
set -u
RUN=$1           # made first: python plan.py --run RUN --compositions same-qwen7b --benchmarks gsm8k
MODEL=${MODEL:-qwen2.5-7b}
cd "$(dirname "$0")"
L=$RUN/logs/$MODEL; mkdir -p $L
export E1_BUDGET=3600
pending() { conda run -n bft-mas python -c "
import sys; sys.path.insert(0,'.')
from jobs import Run
print(len(Run('$RUN').pending('$1', '$MODEL')))"; }
# GPU sets to use (PAIRS="0,1 2,3"; one GPU each for a 3B model: PAIRS="2 3"), one shard of MODEL per set.
# Other users share the GPUs.
read -ra PAIRS <<< "${PAIRS:-0,1 2,3}"
N=${#PAIRS[@]}
round() {
    pids=()
    for i in "${!PAIRS[@]}"; do
        ./v100.sh shard $RUN $1 ${PAIRS[$i]} $MODEL $i $N >> $L/$1-$i.log 2>&1 & pids+=($!)
    done
    codes=""; for p in "${pids[@]}"; do wait $p; codes="$codes $?"; done
    echo "$(date +%T) $1:$codes; $(grep -h "^$1 " $L/$1-*.log | tail -$N | tr '\n' ';')"
    [ -z "$(echo $codes | tr -d ' 0')" ] || { echo "round $1 failed:$codes"; exit 1; }
}
for pass in 1 2 3 4; do
    round answers
    timeout 300 conda run -n bft-mas python grade.py --run $RUN || exit 1
    [ "$(pending answers)" = 0 ] && break
done
[ "${STOP_AFTER:-}" = answers ] && { echo "$(date +%T) ANSWERS DONE"; exit 0; }   # look at them first (DEC-112)
round rankings
round checks
timeout 300 conda run -n bft-mas python grade.py --run $RUN || exit 1
round cft-rankings
timeout 300 conda run -n bft-mas python replay.py --run $RUN --workers 32 || exit 1
timeout 300 conda run -n bft-mas python summary.py --run $RUN > $L/summary.txt || exit 1
echo "$(date +%T) ALL DONE"
