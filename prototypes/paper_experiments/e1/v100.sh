#!/bin/bash
# E1 on the V100 machines (DECISIONS DEC-96). Setup checked on gwhiz1 (4x V100, driver 555, CUDA 12.5) on 2026-10-27.
#
#   ./v100.sh setup                              the inference environment `bft-mas-llm` (vLLM 0.19.1)
#   ./v100.sh download MODEL...                  fetch models into the Hugging Face cache
#   ./v100.sh round RUN ROUND GPUS MODEL...      run one round for these models, one after another,
#                                                on these GPUs (e.g. 0,1); each model's turn is a loop
#                                                of program runs under `timeout 300`
#   ./v100.sh shard RUN ROUND GPUS MODEL I N     the same for one model's I-th of N shards (several GPU
#                                                pairs share one model's round)
#
# Models are the keys of MODELS in common.py. Gated models (llama-3.1-8b, ministral-8b) need a
# Hugging Face token with their licenses accepted: `hf auth login` (huggingface_hub 2.x has no `huggingface-cli`), or HF_TOKEN.
# E1_BUDGET (default 280 s) is each program run's budget: the 5-minute rule (CLAUDE.md) applies unless
# the user exempts the inference runs (DECISIONS O25).
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
ENV=bft-mas-llm
BUDGET="${E1_BUDGET:-280}"
LIMIT=$(( BUDGET > 1000 ? BUDGET * 5 / 4 : BUDGET + 20 ))   # an hour's budget overruns by minutes on long replies (DEC-118)

# The environment's own Python, not `conda run`, which does not pass on the signal `timeout` sends.
PY="$(conda info --base)/envs/$ENV/bin/python"

case "${1:-}" in
setup)
    # vLLM 0.19.1 is the last release whose documentation lists compute capability 7.0 (0.20 dropped the
    # V100). It pins torch 2.10.0; PyTorch's CUDA 12.8 builds keep the V100 up to 2.10, and CUDA 13
    # builds have none. The check below fails if the installed torch has no sm_70 kernels; then
    # reinstall torch 2.10.0 from https://download.pytorch.org/whl/cu126 or .../cu128.
    conda create -y -n "$ENV" python=3.12
    conda run -n "$ENV" python -m pip install "vllm==0.19.1" "huggingface_hub[cli]"
    "$PY" - <<'EOF'                    # not `conda run`, which does not pass a heredoc on stdin
import torch, vllm
archs = torch.cuda.get_arch_list()
print("vllm", vllm.__version__, "torch", torch.__version__, "cuda", torch.version.cuda, "archs", archs)
assert "sm_70" in archs, "this torch build has no V100 (sm_70) kernels"
print("GPUs:", [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())])
EOF
    nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv
    ;;
download)
    shift
    for m in "$@"; do
        repo=$(cd "$HERE" && python3 -c "from common import MODELS; print(MODELS['$m']['repo'])")
        "$(conda info --base)/envs/$ENV/bin/hf" download "$repo" || exit 1
    done
    ;;
round)
    run="$2"; round="$3"; gpus="$4"; shift 4
    for m in "$@"; do
        while true; do
            CUDA_VISIBLE_DEVICES="$gpus" timeout "$LIMIT" "$PY" "$HERE/infer.py" --run "$run" --round "$round" \
                --model "$m" --backend vllm --budget-s "$BUDGET"
            code=$?
            [ $code -eq 0 ] && break                 # nothing left for this model
            [ $code -eq 3 ] && continue              # budget reached: the next run picks up the rest
            # 124: killed at the limit (loading and the first batch took too long: raise E1_BUDGET if the
            # inference runs are exempted, or lower --batch); anything else: an error. Stop either way.
            echo "infer.py stopped with exit code $code for $m ($round); stopping" >&2; exit $code
        done
    done
    ;;
shard)
    run="$2"; round="$3"; gpus="$4"; m="$5"; i="$6"; n="$7"
    while true; do
        CUDA_VISIBLE_DEVICES="$gpus" timeout "$LIMIT" "$PY" "$HERE/infer.py" --run "$run" --round "$round" \
            --model "$m" --backend vllm --budget-s "$BUDGET" --shard "$i/$n"
        code=$?
        [ $code -eq 0 ] && break
        [ $code -eq 3 ] && continue
        echo "infer.py stopped with exit code $code for $m shard $i/$n ($round); stopping" >&2; exit $code
    done
    ;;
*)
    sed -n 2,17p "$0"; exit 2
    ;;
esac
