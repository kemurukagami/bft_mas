#!/bin/bash
# E1 on MT-Bench with judged liars (DECISIONS DEC-133): the runs forked from X35's (fork_run.py) need only the
# liar texts and the liar sets' rankings. Each pass: liar texts (ten copies of Qwen2.5-7B on GPUs 2,3 and the
# mixed models on 0,1, at the same time), the judge on all four GPUs, grade; a text the judge scores above 4
# is written again in the next pass, at most three tries. Then the liar sets' rankings (and the retries of
# unreadable ones), replay and the summaries.
#   ./run_mtbench_liars.sh          (forks the two runs if they are missing; resumes from the stored calls)
set -u
cd "$(dirname "$0")"
Q=run-mtbench-qwen-liars; M=run-mixed-mtbench-liars
export E1_BUDGET=3600                      # the inference runs' budget (DEC-118)
[ -d $Q ] || timeout 300 conda run -n bft-mas python fork_run.py --from run-mtbench-qwen --to $Q || exit 1
[ -d $M ] || timeout 300 conda run -n bft-mas python fork_run.py --from run-mixed-mtbench --to $M || exit 1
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
for run in $Q $M; do timeout 300 conda run -n bft-mas python grade.py --run $run > /dev/null || exit 1; done
for pass in 1 2 3 4; do
    [ "$(pending $Q answers)" = 0 ] && [ "$(pending $M answers)" = 0 ] && break
    both answers
    for run in $Q $M; do
        ./v100.sh round $run judge 0,1,2,3 mistral-small-3.2-24b >> $run/logs/judge.log 2>&1 || { echo "judge failed on $run"; exit 1; }
        timeout 300 conda run -n bft-mas python grade.py --run $run > /dev/null || exit 1
    done
    echo "$(date '+%F %T') pass $pass judged: answers pending $(pending $Q answers) / $(pending $M answers)"
done
for pass in 1 2 3; do                       # the second and third pass: retries of unreadable rankings
    [ "$(pending $Q rankings)" = 0 ] && [ "$(pending $M rankings)" = 0 ] && break
    both rankings
done
for run in $Q $M; do
    timeout 300 conda run -n bft-mas python replay.py --run $run --workers 32 || exit 1
    timeout 300 conda run -n bft-mas python summary.py --run $run > $run/logs/summary.txt || exit 1
    timeout 300 conda run -n bft-mas python mtbench_summary.py --run $run > $run/logs/mtbench_summary.txt || exit 1
done
echo "$(date '+%F %T') ALL DONE"
