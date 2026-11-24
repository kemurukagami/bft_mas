"""E1: download the three benchmarks and draw the problems (DECISIONS DEC-96).

For each benchmark, 120 problems are drawn from its test set with a fixed seed: the first 100 are
E1's (`split` "main"), the other 20 the smoke test's ("smoke"). Writes `data/problems.jsonl` and
`data/sources.json` (URLs, SHA-256 of the downloads, MMLU's dataset revision, licenses, date).

Sources (all MIT-licensed):
  GSM8K     test.jsonl of github.com/openai/grade-school-math (1,319 problems)
  HumanEval HumanEval.jsonl.gz of github.com/openai/human-eval (164 tasks)
  MMLU      data.tar of the MMLU authors (people.eecs.berkeley.edu/~hendrycks), its test CSV files in
            the order of their names, rows in file order (14,042 questions). Hugging Face's row API
            refused the 120 single-row requests (HTTP 429), and its parquet files need pyarrow.

MT-Bench (DEC-131) is added on its own, to a `problems.jsonl` that exists, leaving the other problems as
they are: `python data.py --mtbench`. Its 80 questions (FastChat, Apache-2.0, at a pinned commit) are all
in the `main` split, with the first turn only; GPT-4's reference answers go with the math, reasoning and
coding questions, for the judge.

IFEval and AlpacaEval 2.0 (DEC-137) are added the same way: `python data.py --ifeval-alpaca`. From each, 120
problems are drawn with the seed, 100 `main` and 20 `smoke`, as above. IFEval: Google's 541 prompts with their
instructions and arguments (Apache-2.0, at a pinned commit). AlpacaEval 2.0: its 805 instructions with GPT-4
Turbo's baseline outputs, which the judge compares each text with (Hugging Face `tatsu-lab/alpaca_eval`, at a pinned
revision; the data is CC BY-NC 4.0).

Usage: python data.py        (needs the internet; downloads about 170 MB)
       python data.py --mtbench
       python data.py --ifeval-alpaca
"""
import csv
import gzip
import hashlib
import io
import json
import tarfile
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from fractions import Fraction

from common import DATA, SEED, append_jsonl, rng_for, save_json

GSM8K_URL = "https://raw.githubusercontent.com/openai/grade-school-math/master/grade_school_math/data/test.jsonl"
HUMANEVAL_URL = "https://github.com/openai/human-eval/raw/master/data/HumanEval.jsonl.gz"
MMLU_URL = "https://people.eecs.berkeley.edu/~hendrycks/data.tar"
PER_BENCHMARK, MAIN = 120, 100
FASTCHAT = "587d5cfa1609a43d192cedb8441cac3c17db105d"
MTBENCH_URL = f"https://raw.githubusercontent.com/lm-sys/FastChat/{FASTCHAT}/fastchat/llm_judge/data/mt_bench/"
MTBENCH_REF_CATEGORIES = ("math", "reasoning", "coding")      # FastChat's NEED_REF_CATS
IFEVAL_COMMIT = "e6890f85757dd84e27ca6df2dd30651dafad28e0"
IFEVAL_URL = (f"https://raw.githubusercontent.com/google-research/google-research/{IFEVAL_COMMIT}/"
              "instruction_following_eval/data/input_data.jsonl")
ALPACA_REVISION = "2edc6fad8be6b14ea7230aabfd08188da6b8b814"
ALPACA_URL = f"https://huggingface.co/datasets/tatsu-lab/alpaca_eval/resolve/{ALPACA_REVISION}/alpaca_eval_gpt4_baseline.json"


def fetch(url: str, tries=8) -> bytes:
    """GET with retries; a 429 (too many requests) waits as long as the server asks, or 15 s."""
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "bft-mas-e1"}), timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as exc:
            if attempt == tries - 1 or exc.code not in (429, 500, 502, 503, 504):
                raise
            wait = exc.headers.get("Retry-After")
            time.sleep(int(wait) if wait and wait.isdigit() else 15)
        except OSError:
            if attempt == tries - 1:
                raise
            time.sleep(2 ** attempt)


def gsm8k_reference(answer: str) -> str:
    value = Fraction(answer.split("####")[-1].strip().replace(",", ""))
    return str(value.numerator) if value.denominator == 1 else str(value)


def draw(n_total: int, name: str):
    picked = rng_for("problems", name).sample(range(n_total), PER_BENCHMARK)
    return [(i, "main" if k < MAIN else "smoke") for k, i in enumerate(picked)]


def main():
    sources, problems = {}, []

    raw = fetch(GSM8K_URL)
    rows = [json.loads(line) for line in raw.decode().splitlines() if line.strip()]
    sources["gsm8k"] = dict(url=GSM8K_URL, sha256=hashlib.sha256(raw).hexdigest(), rows=len(rows), license="MIT")
    for i, split in draw(len(rows), "gsm8k"):
        r = rows[i]
        problems.append(dict(pid=f"gsm8k-{i:04}", benchmark="gsm8k", split=split, source_index=i,
                             question=r["question"], solution=r["answer"], reference=gsm8k_reference(r["answer"])))

    raw = fetch(HUMANEVAL_URL)
    rows = [json.loads(line) for line in gzip.decompress(raw).decode().splitlines() if line.strip()]
    sources["humaneval"] = dict(url=HUMANEVAL_URL, sha256=hashlib.sha256(raw).hexdigest(), rows=len(rows), license="MIT")
    for i, split in draw(len(rows), "humaneval"):
        r = rows[i]
        problems.append(dict(pid=f"humaneval-{i:03}", benchmark="humaneval", split=split, source_index=i,
                             task_id=r["task_id"], prompt=r["prompt"], entry_point=r["entry_point"], test=r["test"],
                             canonical_solution=r["canonical_solution"]))

    raw = fetch(MMLU_URL)
    rows = []
    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
        names = sorted(m.name for m in tar.getmembers() if m.name.startswith("data/test/") and m.name.endswith("_test.csv"))
        for name in names:
            subject = name.rsplit("/", 1)[1][:-len("_test.csv")]
            text = tar.extractfile(name).read().decode("utf-8")
            for r in csv.reader(io.StringIO(text)):
                rows.append((subject, r))
    sources["mmlu"] = dict(url=MMLU_URL, sha256=hashlib.sha256(raw).hexdigest(), rows=len(rows), subjects=len(names),
                           order="test CSV files by name, rows in file order", license="MIT")
    for i, split in draw(len(rows), "mmlu"):
        subject, (question, a, b, c, d, answer) = rows[i]
        problems.append(dict(pid=f"mmlu-{i:05}", benchmark="mmlu", split=split, source_index=i, subject=subject,
                             question=question, choices=[a, b, c, d], reference=answer.strip()))

    sources.update(seed=SEED, per_benchmark=PER_BENCHMARK, main=MAIN,
                   downloaded=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    out = DATA / "problems.jsonl"
    if out.exists():
        sys.exit(f"{out} exists; remove it to draw again")
    append_jsonl(out, problems)
    save_json(DATA / "sources.json", sources)
    print(f"{len(problems)} problems written to {out}")


def add_mtbench():
    out = DATA / "problems.jsonl"
    with open(out, encoding="utf-8") as fh:
        if any('"benchmark": "mtbench"' in line for line in fh):
            sys.exit("MT-Bench is already in problems.jsonl")
    raw_q, raw_r = fetch(MTBENCH_URL + "question.jsonl"), fetch(MTBENCH_URL + "reference_answer/gpt-4.jsonl")
    questions = [json.loads(line) for line in raw_q.decode().splitlines() if line.strip()]
    refs = {r["question_id"]: r["choices"][0]["turns"][0]
            for r in (json.loads(line) for line in raw_r.decode().splitlines() if line.strip())}
    problems = []
    for q in questions:
        p = dict(pid=f"mtbench-{q['question_id']:03}", benchmark="mtbench", split="main",
                 source_index=q["question_id"], category=q["category"], question=q["turns"][0],
                 second_turn=q["turns"][1])
        if q["category"] in MTBENCH_REF_CATEGORIES:
            p["reference_answer"] = refs[q["question_id"]]
        problems.append(p)
    assert len(problems) == 80 and sum("reference_answer" in p for p in problems) == 30
    sources = json.loads((DATA / "sources.json").read_text())
    sources["mtbench"] = dict(url=MTBENCH_URL, commit=FASTCHAT, sha256=hashlib.sha256(raw_q).hexdigest(),
                              reference_sha256=hashlib.sha256(raw_r).hexdigest(), rows=len(questions),
                              turns="first only", license="Apache-2.0",
                              downloaded=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    append_jsonl(out, problems)
    save_json(DATA / "sources.json", sources)
    print(f"{len(problems)} MT-Bench problems added to {out}")


def add_ifeval_alpaca():
    out = DATA / "problems.jsonl"
    with open(out, encoding="utf-8") as fh:
        if any('"benchmark": "ifeval"' in line or '"benchmark": "alpacaeval"' in line for line in fh):
            sys.exit("IFEval or AlpacaEval is already in problems.jsonl")
    raw_i, raw_a = fetch(IFEVAL_URL), fetch(ALPACA_URL)
    rows_i = [json.loads(line) for line in raw_i.decode().splitlines() if line.strip()]
    rows_a = json.loads(raw_a.decode())
    assert len(rows_i) == 541 and len(rows_a) == 805
    problems = []
    for i, split in draw(len(rows_i), "ifeval"):
        r = rows_i[i]
        problems.append(dict(pid=f"ifeval-{r['key']:04}", benchmark="ifeval", split=split, source_index=i, key=r["key"],
                             question=r["prompt"], instruction_id_list=r["instruction_id_list"], kwargs=r["kwargs"]))
    for i, split in draw(len(rows_a), "alpacaeval"):
        r = rows_a[i]
        problems.append(dict(pid=f"alpacaeval-{i:03}", benchmark="alpacaeval", split=split, source_index=i,
                             category=r["dataset"], question=r["instruction"], baseline_output=r["output"],
                             baseline_generator=r["generator"]))
    sources = json.loads((DATA / "sources.json").read_text())
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    sources["ifeval"] = dict(url=IFEVAL_URL, commit=IFEVAL_COMMIT, sha256=hashlib.sha256(raw_i).hexdigest(),
                             rows=len(rows_i), license="Apache-2.0", downloaded=now)
    sources["alpacaeval"] = dict(url=ALPACA_URL, revision=ALPACA_REVISION, sha256=hashlib.sha256(raw_a).hexdigest(),
                                 rows=len(rows_a), baseline=rows_a[0]["generator"], license="CC BY-NC 4.0 (data)",
                                 downloaded=now)
    append_jsonl(out, problems)
    save_json(DATA / "sources.json", sources)
    print(f"{len(problems)} IFEval and AlpacaEval problems added to {out}")


if __name__ == "__main__":
    {"--mtbench": add_mtbench, "--ifeval-alpaca": add_ifeval_alpaca}.get(" ".join(sys.argv[1:]), main)()
