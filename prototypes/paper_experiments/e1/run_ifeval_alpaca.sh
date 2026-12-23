#!/bin/bash
# E1 on IFEval and AlpacaEval 2.0 (DECISIONS DEC-137): ten copies of Qwen2.5-7B on GPUs 2,3 and the mixed composition on
# GPUs 0,1, at the same time, round by round; AlpacaEval's judge, Mistral-Small-3.2-24B, on all four GPUs between rounds.
# Answers: up to four passes of answers, judge, grade (a liar text that IFEval's checker passes, or that the judge
# prefers with a probability above 0.05, is written again, at most three tries). Then rankings, checks, the judge (the
# checkers' versions), grade, CFT rankings, a pass for the retries of unreadable rankings and checks, the judge and
# grade again, replay, the summaries and the decision rules (the vote without a fallback).
#   ./run_ifeval_alpaca.sh          (makes the two plans if they are missing; resumes from the stored calls)
set -u
cd "$(dirname "$0")"
Q=run-ifeval-alpaca-qwen; M=run-mixed-ifeval-alpaca
export E1_BUDGET=3600                      # the inference runs' budget (DEC-118)
[ -f $Q/plan.json ] || python3 plan.py --run $Q --compositions same-qwen7b --benchmarks ifeval,alpacaeval || exit 1
[ -f $M/plan.json ] || python3 plan.py --run $M --compositions mixed --benchmarks ifeval,alpacaeval || exit 1
mkdir -p $Q/logs $M/logs
MODELS=$(python3 -c "from common import MIXED; print(' '.join(MIXED))")
pending() { timeout 300 conda run -n bft-mas python -c "
from jobs import Run
print(len(Run('$1').pending('$2')))"; }
both() {   # round: Qwen on GPUs 2,3 and the mixed models on 0,1 at the same time
    ./v100.sh round $Q $1 2,3 qwen2.5-7b >> $Q/logs/$1.log 2>&1 & q=$!
    ./v100.sh round $M $1 0,1 $MODELS >> $M/logs/$1.log 2>&1 & m=$!
    wait $q; cq=$?; wait $m; cm=$?
    echo "$(date '+%F %T') $1: $Q exit $cq, $M exit $cm"
    [ $cq = 0 ] && [ $cm = 0 ] || exit 1
}
judge_grade() {   # the judge on all four GPUs, then grade, for both runs
    for run in $Q $M; do
        ./v100.sh round $run judge 0,1,2,3 mistral-small-3.2-24b >> $run/logs/judge.log 2>&1 || { echo "judge failed on $run"; exit 1; }
        timeout 300 conda run -n bft-mas python grade.py --run $run || exit 1
    done
    echo "$(date '+%F %T') judged and graded"
}
for run in $Q $M; do timeout 300 conda run -n bft-mas python grade.py --run $run > /dev/null || exit 1; done
for pass in 1 2 3 4; do
    [ "$(pending $Q answers)" = 0 ] && [ "$(pending $M answers)" = 0 ] && break
    both answers
    judge_grade
    echo "$(date '+%F %T') answers pass $pass: pending $(pending $Q answers) / $(pending $M answers)"
done
both rankings
both checks
judge_grade
both cft-rankings
for pass in 1 2; do                         # retries of unreadable rankings, checks and CFT rankings
    left=0
    for r in rankings checks cft-rankings; do
        n=$(( $(pending $Q $r) + $(pending $M $r) ))
        [ $n = 0 ] || { both $r; left=1; }
    done
    [ $left = 0 ] && break
done
judge_grade
for run in $Q $M; do
    timeout 300 conda run -n bft-mas python replay.py --run $run --workers 32 || exit 1
    timeout 300 conda run -n bft-mas python summary.py --run $run > $run/logs/summary.txt || exit 1
    timeout 300 conda run -n bft-mas python mtbench_summary.py --run $run > $run/logs/freetext_summary.txt || exit 1
    timeout 300 conda run -n bft-mas python rule_compare.py --run $run --workers 32 > $run/logs/rules.log || exit 1
done
timeout 300 conda run -n bft-mas python rule_compare.py --summary --run $Q --run $M > $Q/logs/rules_summary.txt || exit 1
echo "$(date '+%F %T') ALL DONE"
