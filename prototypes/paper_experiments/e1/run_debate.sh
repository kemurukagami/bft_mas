#!/bin/bash
# The debate baseline (DECISIONS DEC-178) on the V100 machine: both debate rounds for every model of a plan,
# split over GPU pairs (DEBATE_GPU_PAIRS, default "0,1 2,3"; DEC-180), round 1 for all models before round 2. Each model's turn is a loop of program
# runs of at most E1_BUDGET seconds (default 280: the 5-minute rule), like `v100.sh round`.
#
#   ./run_debate.sh OUT_DIR MODEL...
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
PY="$(conda info --base)/envs/bft-mas-llm/bin/python"
BUDGET="${E1_BUDGET:-280}"
LIMIT=$(( BUDGET + 20 ))
out="$1"; shift
models=("$@")

turns() {   # turns ROUND GPUS MODEL...: one model after another on one GPU pair
    local round="$1" gpus="$2"; shift 2
    for m in "$@"; do
        local tries=0
        while true; do
            (cd "$HERE" && CUDA_VISIBLE_DEVICES="$gpus" timeout "$LIMIT" "$PY" debate.py infer --out "$out" \
                --round "$round" --model "$m" --budget-s "$BUDGET")
            code=$?
            [ $code -eq 0 ] && break
            [ $code -eq 3 ] && { tries=0; continue; }
            # A failed run (e.g. out of memory when another user's process takes GPU memory, DEC-181) can leave
            # its vLLM workers orphaned, holding the GPUs: kill ours, wait, and resume from the stored calls.
            pkill -9 -u "$USER" -P 1 -f "VLLM::" 2>/dev/null
            tries=$(( tries + 1 ))
            if [ $tries -le "${DEBATE_RETRIES:-5}" ]; then
                echo "debate.py exit code $code for $m (round $round), retry $tries after 120 s" >&2; sleep 120; continue
            fi
            echo "debate.py stopped with exit code $code for $m (round $round)" >&2; return $code
        done
    done
}

read -r -a pairs <<< "${DEBATE_GPU_PAIRS:-0,1 2,3}"
np=${#pairs[@]}
per=$(( (${#models[@]} + np - 1) / np ))
for round in 1 2; do
    pids=()
    for i in "${!pairs[@]}"; do
        turns "$round" "${pairs[$i]}" "${models[@]:$(( i * per )):$per}" & pids+=($!)
    done
    fail=0
    for p in "${pids[@]}"; do wait "$p" || fail=1; done
    if [ $fail -ne 0 ]; then echo "round $round failed" >&2; exit 1; fi
done
(cd "$HERE" && "$PY" debate.py status --out "$out")
