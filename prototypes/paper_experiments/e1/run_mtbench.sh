#!/bin/bash
# E1 on MT-Bench (DECISIONS DEC-131): ten copies of Qwen2.5-7B on GPUs 2 and 3 and the mixed composition on
# GPUs 0 and 1, at the same time, each through every model round (run_qwen.sh, run_mixed.sh; their grade and
# replay steps find no judge scores yet and are repeated below); then the judge, Mistral-Small-3.2-24B, on
# all four GPUs, for both runs; then grade, replay, the summaries.
#   ./run_mtbench.sh            (makes the two plans if they are missing; resumes from the stored calls)
#   SKIP_MODELS=1 ./run_mtbench.sh    only the judge and what follows it
set -u
cd "$(dirname "$0")"
Q=run-mtbench-qwen; M=run-mixed-mtbench
export E1_BUDGET=3600                      # the inference runs' budget (DEC-118)
[ -f $Q/plan.json ] || python3 plan.py --run $Q --compositions same-qwen7b --benchmarks mtbench || exit 1
[ -f $M/plan.json ] || python3 plan.py --run $M --compositions mixed --benchmarks mtbench || exit 1
mkdir -p $Q/logs $M/logs
if [ -z "${SKIP_MODELS:-}" ]; then
    MODEL=qwen2.5-7b PAIRS="2,3" ./run_qwen.sh $Q > $Q/logs/run.log 2>&1 & q=$!
    GPUS="0 1" ./run_mixed.sh $M > $M/logs/run.log 2>&1 & m=$!
    wait $q; cq=$?; wait $m; cm=$?
    echo "$(date '+%F %T') models done: $Q exit $cq, $M exit $cm"
    [ $cq = 0 ] && [ $cm = 0 ] || exit 1
fi
for run in $Q $M; do
    ./v100.sh round $run judge 0,1,2,3 mistral-small-3.2-24b >> $run/logs/judge.log 2>&1 || { echo "judge failed on $run"; exit 1; }
    timeout 300 conda run -n bft-mas python grade.py --run $run || exit 1
    timeout 300 conda run -n bft-mas python replay.py --run $run --workers 32 || exit 1
    timeout 300 conda run -n bft-mas python summary.py --run $run > $run/logs/summary.txt || exit 1
    timeout 300 conda run -n bft-mas python mtbench_summary.py --run $run > $run/logs/mtbench_summary.txt || exit 1
done
echo "$(date '+%F %T') ALL DONE"
