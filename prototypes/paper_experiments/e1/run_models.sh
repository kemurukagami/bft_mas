#!/bin/bash
# E1's queue (DECISIONS DEC-112, DEC-118, DEC-122): run_qwen.sh for each model in turn on two GPUs (GPUS, default
# "2 3"), one shard per GPU for a model of tp 1, one shard over both otherwise. A model whose run fails is tried again, up to three
# times: a shard that reaches its hour inside a batch is stopped by its time limit, and the next try resumes
# from the stored calls.
#   GPUS="0 1" ./run_models.sh RUN model [model ...]   (STOP_AFTER=answers stops each model after its answers)
cd "$(dirname "$0")"
RUN=$1; shift
read -ra G <<< "${GPUS:-2 3}"
for m in "$@"; do
    tp=$(python3 -c "from common import MODELS; print(MODELS['$m']['tp'])")
    [ "$tp" = 1 ] && pairs="${G[0]} ${G[1]}" || pairs="${G[0]},${G[1]}"
    for try in 1 2 3; do
        echo "$(date '+%F %T') === $RUN $m (tp $tp, GPUs $pairs), try $try"
        MODEL=$m PAIRS="$pairs" ./run_qwen.sh "$RUN" && break
        echo "$(date '+%F %T') FAILED $RUN $m, try $try"
    done
done
echo "$(date '+%F %T') QUEUE DONE $RUN"
