#!/bin/bash
# DECISIONS DEC-126: GPUs 0 and 1 run the mixed composition on MMLU/HumanEval, then Llama-3.1-8B alone on
# MMLU/HumanEval; GPUs 2 and 3 run Llama alone on GSM8K, then the k variants of the other seven models.
cd "$(dirname "$0")"
( ./run_mixed.sh run-mixed-mmlu-humaneval > run-mixed-mmlu-humaneval/logs/run.log 2>&1
  GPUS="0 1" ./run_models.sh run-mmlu-humaneval llama-3.1-8b ) > logs-126-a.log 2>&1 &
( GPUS="2 3" ./run_models.sh run-qwen-gsm8k llama-3.1-8b falcon3-7b olmo-3-7b granite-3.3-8b internlm3-8b \
      phi-4-mini qwen2.5-3b glm-4-9b ) > logs-126-b.log 2>&1 &
wait
