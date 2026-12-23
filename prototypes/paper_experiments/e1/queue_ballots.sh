#!/bin/bash
# Waits for the GSM8K ballot run (launcher PID $1) to end, then runs the MMLU/HumanEval one on GPUs 0,1 (DEC-158).
while kill -0 "$1" 2>/dev/null; do sleep 60; done
cd "$(dirname "$0")"
GPUS="0 1" exec ./run_ballots.sh run-mixed-mmlu-humaneval
