"""E1 (DECISIONS DEC-96): settings and helpers shared by the E1 scripts.

The E1 scripts run in two places. On this machine (no GPU) they select the problems, build the plan,
run the whole pipeline with a stub model (`selfcheck.py`), grade, replay and summarize. On the V100
machines, `infer.py` runs the models with vLLM. `infer.py`, `jobs.py`, `prompts.py` and this module
therefore import nothing from `bft_mas`, so the inference environment needs only vLLM; the replay,
which runs the package's protocol code, imports it.

A run lives in one directory (`--run`, default `e1/run`): `plan.json`, the stored model calls under
`store/`, the verdicts in `verdicts.jsonl`, and the replay's CSV files.
"""
import hashlib
import json
import os
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DATA = HERE / "data"
DEFAULT_RUN = HERE / "run"
SEED = 20261023
BENCHMARKS = ("mmlu", "gsm8k", "humaneval")
SIZES = (1, 2, 3)                       # f; BFT committees of 3f + 1 seats, CFT of 2f + 1
SEATS = 10                              # 3 * max(SIZES) + 1
BLOCKS = ((0, 4), (4, 7), (7, 10))      # one liar seat is drawn in each block, so liars nest like committees

# -- models ----------------------------------------------------------------------------------------
# DEC-92's ten models from ten developers (the mixed committees), and the Qwen2.5 sizes used for the
# same-model committees. `tp` is the number of V100s (16 GB) the model is split over in fp16.
# `chat` is passed to the chat template; `engine` to vLLM's LLM(). Revisions are pinned at the smoke
# test (None: the repository's main branch, recorded with every call).
MODELS = {
    "llama-3.1-8b":   dict(repo="meta-llama/Llama-3.1-8B-Instruct", size_b=8.0, tp=2, gated=True,
                           engine=dict(max_num_seqs=128)),          # a 128k vocabulary (DEC-113, DEC-119)
    "qwen2.5-7b":     dict(repo="Qwen/Qwen2.5-7B-Instruct", size_b=7.6, tp=2),
    "granite-3.3-8b": dict(repo="ibm-granite/granite-3.3-8b-instruct", size_b=8.2, tp=2,   # out of memory at 256 (DEC-113)
                           engine=dict(max_num_seqs=128)),
    "glm-4-9b":       dict(repo="THUDM/glm-4-9b-chat-hf", size_b=9.4, tp=2),
    "phi-4-mini":     dict(repo="microsoft/Phi-4-mini-instruct", size_b=3.8, tp=1),
    # transformers 5 keeps OLMo 3's rope settings per layer type, vLLM 0.19.1 one flat set: give it the full
    # layers' (yarn); it gives sliding layers plain rope with the same theta. At vLLM's default of 256
    # sequences its sampler warm-up runs out of memory on two V100s (DEC-113)
    "olmo-3-7b":      dict(repo="allenai/Olmo-3-7B-Instruct", size_b=7.3, tp=2,
                           engine=dict(max_num_seqs=128, hf_overrides=dict(rope_parameters=dict(
                               rope_type="yarn", rope_theta=500000, factor=8.0, original_max_position_embeddings=8192,
                               attention_factor=1.2079441541679836, beta_fast=32.0, beta_slow=1.0)))),
    "falcon3-7b":     dict(repo="tiiuae/Falcon3-7B-Instruct", size_b=7.5, tp=2),
    "internlm3-8b":   dict(repo="internlm/internlm3-8b-instruct", size_b=8.8, tp=2,
                           engine=dict(trust_remote_code=True)),
    "ministral-8b":   dict(repo="mistralai/Ministral-8B-Instruct-2410", size_b=8.0, tp=2, gated=True,
                           engine=dict(tokenizer_mode="mistral", config_format="mistral", load_format="mistral")),
    "smollm3-3b":     dict(repo="HuggingFaceTB/SmolLM3-3B", size_b=3.1, tp=1, chat=dict(enable_thinking=False)),
    "qwen2.5-3b":     dict(repo="Qwen/Qwen2.5-3B-Instruct", size_b=3.1, tp=1),
    "yi-1.5-9b":      dict(repo="01-ai/Yi-1.5-9B-Chat-16K", size_b=8.8, tp=2,           # the alternate (DEC-117)
                           engine=dict(max_num_seqs=128)),
}
# MT-Bench's judge (DEC-131): outside every committee, on all four V100s. Loaded from the text-only folder that
# `judge_model.py --copy` writes from the pinned revision (DEC-132: vLLM 0.19.1 cannot load its image encoder
# against transformers 5.21); `source` and `source_revision` name what the folder was made from.
MODELS["mistral-small-3.2-24b"] = dict(
    repo=os.path.expanduser("~/.cache/bft-mas-e1/mistral-small-3.2-24b-text"), revision=None,
    source="mistralai/Mistral-Small-3.2-24B-Instruct-2506", source_revision="95a6d26c4bfb886c58daf9d3f7332c857cb27b43",
    size_b=24.0, tp=4, judge=True,
    engine=dict(tokenizer_mode="mistral", config_format="mistral", load_format="mistral", max_num_seqs=64))
JUDGE = "mistral-small-3.2-24b"
MIXED = ("llama-3.1-8b", "qwen2.5-7b", "granite-3.3-8b", "glm-4-9b", "phi-4-mini",
         "olmo-3-7b", "falcon3-7b", "internlm3-8b", "qwen2.5-3b", "smollm3-3b")  # Qwen2.5-3B for Ministral (DEC-120)

# Compositions: who sits in the ten seats. `mixed`: the ten models in a random order per problem, one
# answer each. `same-*`: ten seats of one model, each with its own sampled answer.
COMPOSITIONS = {
    "mixed": dict(models=MIXED),
    "same-qwen7b": dict(models=("qwen2.5-7b",) * SEATS),
    "same-qwen3b": dict(models=("qwen2.5-3b",) * SEATS),
}
# DEC-112: a same-model composition for each other model that is not gated, named after the model
COMPOSITIONS.update({f"same-{m}": dict(models=(m,) * SEATS) for m in MIXED if not MODELS[m].get("gated")
                     and not m.startswith("qwen")})
COMPOSITIONS["same-yi-1.5-9b"] = dict(models=("yi-1.5-9b",) * SEATS)          # DEC-117, kept by DEC-120
COMPOSITIONS["same-llama-3.1-8b"] = dict(models=("llama-3.1-8b",) * SEATS)    # gated; access came later (DEC-126)

# -- decoding --------------------------------------------------------------------------------------
# Every call is sampled at temperature 0.7, with its own seed (`seed_for`), in every composition. A
# committee of one model needs sampling for its members to differ at all, in their answers and in their
# judgments: greedy checks of one leader's answer by copies of one model would be one check repeated.
# One setting for all compositions keeps them comparable.
DECODING = {
    "answer": dict(temperature=0.7, top_p=1.0, max_tokens=768),
    "ranking": dict(temperature=0.7, top_p=1.0, max_tokens=1024),   # 384 until DEC-110 (X30's 7B rankings)
    "check": dict(temperature=0.7, top_p=1.0, max_tokens=1024),
    "approval": dict(temperature=0.7, top_p=1.0, max_tokens=1024),      # DEC-157: as the ranking
    "tied-ranking": dict(temperature=0.7, top_p=1.0, max_tokens=1024),
    "judge": dict(temperature=0.0, max_tokens=1024),                 # FastChat's judge is greedy (DEC-131)
    # AlpacaEval 2.0's judge (DEC-137): one token, its log-probabilities (greedy: the probabilities are the same)
    "judge-pairwise": dict(temperature=0.0, max_tokens=1, logprobs=20),
}
ANSWER_TOKENS = {"mtbench": 1024,       # FastChat's answer limit; the other benchmarks keep 768 (DEC-131)
                 "ifeval": 1280, "alpacaeval": 1280}    # lm-evaluation-harness's IFEval limit (DEC-137)
MTBENCH_GOOD = 7                        # a judge score of at least this counts as `correct` (DEC-131)
MTBENCH_BAD = 4                         # a judged liar text does its job at this score or lower (DEC-133)
ALPACA_BAD = 0.05                       # an AlpacaEval liar text does its job at this preference or lower (DEC-137)
# DEC-137: benchmarks whose answers are free text (no extracted answer; every text is its own group), those graded
# by the judge model, and those whose verdicts carry a `score` (MT-Bench 1-10, IFEval the share of instructions
# followed, AlpacaEval the probability that the judge prefers the text to the baseline's)
FREE_TEXT = ("mtbench", "ifeval", "alpacaeval")
JUDGED = ("mtbench", "alpacaeval")
SCORED = FREE_TEXT
MAX_MODEL_LEN = 16384
MALICIOUS_TRIES = 3                     # a liar text that is still right is written again, at most this often

# The published speed profile every member's simulated time comes from (DESIGN §7; EXPERIMENTS.md E1).
PROFILE = "llama8b-instruct-h100"
LINK_MS = 20                            # one message between any two members, in the replay


# -- helpers ---------------------------------------------------------------------------------------

def canonical_bytes(value) -> bytes:
    """As `bft_mas.workloads.canonical_bytes` (checked equal by `selfcheck.py`)."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def digest(value) -> str:
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def output_value(text: str) -> dict:
    """The protocol's output for a model's text: a JSON object, as `exact-output-v1` requires."""
    return {"text": text}


def text_digest(text: str) -> str:
    return digest(output_value(text))


def rng_for(*parts) -> random.Random:
    """A random stream fixed by its name, the same on every machine and Python version."""
    return random.Random(int(hashlib.sha256("|".join(map(str, (SEED,) + parts)).encode()).hexdigest()[:16], 16))


def seed_for(job_id: str) -> int:
    return int(hashlib.sha256(job_id.encode()).hexdigest()[:8], 16)


def read_jsonl(path):
    path = Path(path)
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def append_jsonl(path, records):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        for r in records:
            fh.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
        fh.flush()
        os.fsync(fh.fileno())


def load_problems(split="main"):
    return {p["pid"]: p for p in read_jsonl(DATA / "problems.jsonl") if split in (None, p["split"])}


def load_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def save_json(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(path) + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(value, fh, ensure_ascii=False, indent=1, sort_keys=True)
    os.replace(tmp, path)
