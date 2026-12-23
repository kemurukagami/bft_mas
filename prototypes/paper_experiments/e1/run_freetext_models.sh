#!/bin/bash
# E1's free-text benchmarks (IFEval, AlpacaEval 2.0, MT-Bench with judged liars) for the nine one-model committees
# other than Qwen2.5-7B (DECISIONS DEC-143), in one run. Two queues in step, round by round: GPUs 0,1 and GPUs 2,3,
# each model in turn (tp 1: one shard per GPU; tp 2: one shard over both); the judge, Mistral-Small-3.2-24B, on all
# four GPUs between rounds. The steps are DEC-137's (run_ifeval_alpaca.sh): up to four passes of answers, judge and
# grade (liar texts retried), rankings, checks, judge, grade, CFT rankings, retries of unreadable replies, judge,
# grade, replay, the summaries and the decision rules (the vote without a fallback).
#   ./run_freetext_models.sh          (makes the plan if it is missing; resumes from the stored calls)
set -u
cd "$(dirname "$0")"
R=run-freetext-models
A="llama-3.1-8b granite-3.3-8b glm-4-9b phi-4-mini qwen2.5-3b"     # GPUs 0,1
B="olmo-3-7b falcon3-7b internlm3-8b smollm3-3b"                    # GPUs 2,3
export E1_BUDGET=3600                      # the inference runs' budget (DEC-118)
export E1_GPU_UTIL=0.87                    # room for other users of the GPUs (DEC-144)
[ -f $R/plan.json ] || python3 plan.py --run $R --benchmarks ifeval,alpacaeval,mtbench --mtbench-liars judged \
    --compositions same-llama-3.1-8b,same-granite-3.3-8b,same-glm-4-9b,same-phi-4-mini,same-qwen3b,same-olmo-3-7b,same-falcon3-7b,same-internlm3-8b,same-smollm3-3b \
    || exit 1
mkdir -p $R/logs
pending() { timeout 300 conda run -n bft-mas python -c "
from jobs import Run
print(len(Run('$R').pending('$1')))"; }
model() {   # model ROUND G0 G1 M: one model's round on GPUs G0 and G1, tried up to three times
    local round=$1 g0=$2 g1=$3 m=$4 tp try c0 c1
    tp=$(python3 -c "from common import MODELS; print(MODELS['$m']['tp'])")
    mkdir -p $R/logs/$m
    for try in 1 2 3; do
        if [ "$tp" = 1 ]; then
            ./v100.sh shard $R $round $g0 $m 0 2 >> $R/logs/$m/$round-0.log 2>&1 & p0=$!
            ./v100.sh shard $R $round $g1 $m 1 2 >> $R/logs/$m/$round-1.log 2>&1 & p1=$!
            wait $p0; c0=$?; wait $p1; c1=$?
        else
            ./v100.sh shard $R $round $g0,$g1 $m 0 1 >> $R/logs/$m/$round-0.log 2>&1; c0=$?; c1=0
        fi
        [ $c0 = 0 ] && [ $c1 = 0 ] && return 0
        orphans; echo "$(date '+%F %T') $m $round failed (exit $c0 $c1), try $try"
        [ $try = 3 ] || sleep 300
    done
    return 1
}
queue() {   # queue ROUND G0 G1 MODEL...
    local round=$1 g0=$2 g1=$3 m; shift 3
    for m in "$@"; do model $round $g0 $g1 $m || return 1; done
}
both() {
    queue $1 0 1 $A & a=$!
    queue $1 2 3 $B & b=$!
    wait $a; ca=$?; wait $b; cb=$?
    echo "$(date '+%F %T') $1: GPUs 0,1 exit $ca, GPUs 2,3 exit $cb"
    [ $ca = 0 ] && [ $cb = 0 ] || exit 1
}
orphans() {   # vLLM workers left holding GPUs by a crashed run of ours (their parent gone)
    local p
    for p in $(pgrep -u "$(id -u)" -P 1 -f "^VLLM::"); do kill -9 $p; done; sleep 5
}
judge_grade() {   # other users share the GPUs: a judge that runs out of memory is tried again, 10 minutes later
    local try
    for try in 1 2 3; do
        ./v100.sh round $R judge 0,1,2,3 mistral-small-3.2-24b >> $R/logs/judge.log 2>&1 && break
        orphans; echo "$(date '+%F %T') judge failed, try $try"
        [ $try = 3 ] && { echo "judge failed"; exit 1; }
        sleep 600
    done
    timeout 300 conda run -n bft-mas python grade.py --run $R || exit 1
    echo "$(date '+%F %T') judged and graded"
}
timeout 300 conda run -n bft-mas python grade.py --run $R > /dev/null || exit 1
for pass in 1 2 3 4; do
    [ "$(pending answers)" = 0 ] && break
    both answers
    judge_grade
    echo "$(date '+%F %T') answers pass $pass: pending $(pending answers)"
done
both rankings
both checks
judge_grade
both cft-rankings
for pass in 1 2; do                         # retries of unreadable rankings, checks and CFT rankings
    left=0
    for r in rankings checks cft-rankings; do
        [ "$(pending $r)" = 0 ] || { both $r; left=1; }
    done
    [ $left = 0 ] && break
done
judge_grade
timeout 300 conda run -n bft-mas python replay.py --run $R --workers 64 || exit 1
timeout 300 conda run -n bft-mas python summary.py --run $R > $R/logs/summary.txt || exit 1
timeout 300 conda run -n bft-mas python mtbench_summary.py --run $R > $R/logs/freetext_summary.txt || exit 1
timeout 300 conda run -n bft-mas python rule_compare.py --run $R --workers 64 > $R/logs/rules.log || exit 1
timeout 300 conda run -n bft-mas python rule_compare.py --summary --run $R > $R/logs/rules_summary.txt || exit 1
echo "$(date '+%F %T') ALL DONE"
