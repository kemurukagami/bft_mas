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

Usage: python data.py        (needs the internet; downloads about 170 MB)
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


if __name__ == "__main__":
    main()
