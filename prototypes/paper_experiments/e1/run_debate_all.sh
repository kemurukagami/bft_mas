#!/bin/bash
# The debate baseline's full run (DECISIONS DEC-179), one plan after another: the mixed composition (GSM8K,
# then MMLU), then the ten same-model compositions (GSM8K, then MMLU). Each plan: ./run_debate.sh, then its
# summary. Stops at the first plan that fails.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
PY="$(conda info --base)/envs/bft-mas-llm/bin/python"
MODELS=$(cd "$HERE" && "$PY" -c "from common import MIXED; print(' '.join(MIXED))")
for out in run-debate-mixed-gsm8k run-debate-mixed-mmlu run-debate-same-gsm8k run-debate-same-mmlu; do
    echo "== $out start $(date -Is)"
    (cd "$HERE" && ./run_debate.sh "$out" $MODELS >> "$out/logs/run.log" 2>&1) || { echo "== $out FAILED $(date -Is)"; exit 1; }
    (cd "$HERE" && timeout 290 "$PY" debate.py summary --out "$out" > "$out/summary.txt" 2>&1)
    echo "== $out done $(date -Is)"
done
echo "== all done $(date -Is)"
