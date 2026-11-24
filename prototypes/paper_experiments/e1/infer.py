"""E1: run one model's pending calls of one round, then exit (DECISIONS DEC-96).

  python infer.py --run DIR --round answers --model qwen2.5-7b --backend vllm [--budget-s 280]
                  [--batch 64] [--shard I/N] [--tag NAME]

- Loads the model once, works through its pending jobs in a fixed order, stores each finished batch,
  and stops before a batch that would end past the budget (the first batch measures the rate). A second run skips
  the stored calls. Under the 5-minute rule (CLAUDE.md) the budget is 280 s and every program run
  reloads its model; `--budget-s` is larger if the inference runs are exempted (DECISIONS O25).
- `--shard I/N` takes the jobs whose ID hashes to I modulo N, so several copies of one model (on
  different GPU pairs) can share a round. Each writes its own store file (`--tag`, default the host
  name and shard).
- Backends: `vllm` (the V100 machines: fp16, the model's tensor-parallel size, a per-call seed), and
  `stub` (this machine: no model; `stub.py` writes plausible replies, to test the pipeline).
Every stored call has the reply, its token counts, finish reason, time, sampling and engine. A call that asks for
log-probabilities (AlpacaEval's judge, DEC-137) also stores the first token's (`top_logprobs`). A call's `max_tokens`
is clipped so that prompt and reply fit `MAX_MODEL_LEN` (`max_tokens_used`); a prompt that cannot fit gets an empty
reply with `finish_reason` `too-long` instead of stopping the batch (DEC-137).
"""
import argparse
import hashlib
import os
import sys
import time
from datetime import datetime, timezone

from common import DEFAULT_RUN, MAX_MODEL_LEN, MODELS
from jobs import ROUNDS, Run


class VllmBackend:
    def __init__(self, model_key: str):
        import vllm                                                   # only on the V100 machines
        from vllm import LLM, SamplingParams
        spec = MODELS[model_key]
        self.SamplingParams = SamplingParams
        self.chat_kwargs = spec.get("chat")
        self.llm = LLM(model=spec["repo"], revision=spec.get("revision"), tensor_parallel_size=spec["tp"],
                       dtype="half", max_model_len=MAX_MODEL_LEN, gpu_memory_utilization=float(os.environ.get("E1_GPU_UTIL", "0.90")), seed=0,   # DEC-144
                       **spec.get("engine", {}))
        self.info = dict(name="vllm", version=vllm.__version__, repo=spec["repo"], revision=spec.get("revision"),
                         dtype="float16", tp=spec["tp"], gpus=os.environ.get("CUDA_VISIBLE_DEVICES"))

    def _room(self, job) -> int:
        """Tokens left for the reply: the context less the prompt's tokens and a margin for the chat template."""
        text = (job.get("system") or "") + job["prompt"]
        try:
            n = len(self.llm.get_tokenizer().encode(text))
        except Exception:                                             # a tokenizer without `encode(text)`
            n = len(text) // 2
        return MAX_MODEL_LEN - n - 128

    def generate(self, jobs):
        rooms = [self._room(j) for j in jobs]
        fit = [i for i, room in enumerate(rooms) if room >= 16]
        out = [dict(text="", prompt_tokens=None, output_tokens=0, finish_reason="too-long", max_tokens_used=0)
               for _ in jobs]
        if not fit:
            return out
        convs = [([{"role": "system", "content": jobs[i]["system"]}] if "system" in jobs[i] else [])
                 + [{"role": "user", "content": jobs[i]["prompt"]}] for i in fit]
        used = [min(jobs[i]["sampling"]["max_tokens"], rooms[i]) for i in fit]
        params = [self.SamplingParams(**dict(jobs[i]["sampling"], max_tokens=m)) for i, m in zip(fit, used)]
        kwargs = {"chat_template_kwargs": self.chat_kwargs} if self.chat_kwargs else {}
        outs = self.llm.chat(convs, sampling_params=params, use_tqdm=False, **kwargs)
        for i, m, o in zip(fit, used, outs):
            c = o.outputs[0]
            out[i] = dict(text=c.text, prompt_tokens=len(o.prompt_token_ids), output_tokens=len(c.token_ids),
                          finish_reason=c.finish_reason)
            if m != jobs[i]["sampling"]["max_tokens"]:
                out[i]["max_tokens_used"] = m
            if jobs[i]["sampling"].get("logprobs") and c.logprobs:
                out[i]["top_logprobs"] = sorted(
                    (dict(token=lp.decoded_token, token_id=tid, logprob=lp.logprob) for tid, lp in c.logprobs[0].items()),
                    key=lambda t: -t["logprob"])
        return out


def shard_of(job_id: str, n: int) -> int:
    return int(hashlib.sha256(job_id.encode()).hexdigest(), 16) % n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=str(DEFAULT_RUN))
    ap.add_argument("--round", required=True, choices=ROUNDS)                   # `judge`: MT-Bench's judge (DEC-131)
    ap.add_argument("--model", required=True, choices=sorted(MODELS))
    ap.add_argument("--backend", default="vllm", choices=("vllm", "stub"))
    ap.add_argument("--budget-s", type=float, default=280)
    ap.add_argument("--batch", type=int, default=64, help="the largest batch")
    ap.add_argument("--shard", default="0/1")
    ap.add_argument("--tag", default=None)
    args = ap.parse_args()
    start = time.monotonic()
    i, n = (int(x) for x in args.shard.split("/"))
    run = Run(args.run)
    jobs = [j for j in run.pending(args.round, args.model) if shard_of(j["id"], n) == i]
    if not jobs:
        print(f"{args.round} {args.model}: nothing pending")
        return
    if args.backend == "stub":
        from stub import StubBackend
        backend = StubBackend(run)
    else:
        backend = VllmBackend(args.model)
    tag = args.tag or f"{os.uname().nodename}-{i}of{n}"
    # The first batch is small, to measure the time per call after the model load; later batches are as
    # large as the rest of the budget allows at the slowest rate seen so far, with a 50% margin.
    done, per_call = 0, None
    while done < len(jobs):
        left_s = args.budget_s - (time.monotonic() - start)
        size = min(8, args.batch) if per_call is None else min(args.batch, int(left_s / (1.5 * per_call)))
        if size < 1 or left_s <= 0:
            break
        batch = jobs[done:done + size]
        t = time.monotonic()
        replies = backend.generate(batch)
        seconds = time.monotonic() - t
        per_call = max(per_call or 0.0, seconds / len(batch))
        at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        run.store(args.round, args.model, [
            dict(id=j["id"], round=args.round, model=args.model, kind=j["kind"], prompt_sha256=j["prompt_sha256"],
                 sampling=j["sampling"], meta=j["meta"], engine=backend.info, batch_seconds=round(seconds, 3),
                 batch_size=len(batch), at=at, **r)
            for j, r in zip(batch, replies)], tag=tag)
        done += len(batch)
    run.reload()                                     # count again: a pass can create retries of unreadable replies
    left = len([j for j in run.pending(args.round, args.model) if shard_of(j["id"], n) == i])
    print(f"{args.round} {args.model}: {done} calls stored, {left} left, {time.monotonic() - start:.0f} s")
    sys.exit(0 if left == 0 else 3)                   # 3: run it again for the rest


if __name__ == "__main__":
    main()
