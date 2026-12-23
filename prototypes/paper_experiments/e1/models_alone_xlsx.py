"""E1: the ten models alone, not committees (DECISIONS DEC-146). Writes e1_models_alone.xlsx.

Each model's ten honest samples per main-split problem (`ans:<model>:<pid>:h<i>`), graded by the run's stored
verdicts; liar texts are left out. GSM8K from run-qwen-gsm8k, MMLU and HumanEval from run-mmlu-humaneval;
free text: Qwen2.5-7B from run-ifeval-alpaca-qwen and run-mtbench-qwen, the other nine from run-freetext-models.

Latency, two ways:
- modeled: the time the replays give a call (as `replay.run_ms`: ttft + prefill per 1k prompt tokens + tpot x output
  tokens, the published profile `llama8b-instruct-h100`, the same for every model), so it differs between models
  only through their token counts;
- measured on the V100s: a batch's wall seconds over its size. vLLM runs a batch's calls together, so no single
  call's latency was measured; this is the time per answer at the batch sizes used, on tp 1 or tp 2.

  ~/miniconda3/envs/bft-mas-llm/bin/python models_alone_xlsx.py [--out e1_models_alone.xlsx]
"""
import argparse, glob, json, os, statistics as st
from collections import defaultdict

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font

from common import MIXED, MODELS, PROFILE, REPO, text_digest

_P = next(n for n in json.load(open(REPO / "examples" / "catalogs" / "published_nodes.json"))["nodes"]
          if n["name"] == PROFILE)


def run_ms(call):          # replay.run_ms, without importing the package (this runs in bft-mas-llm, for openpyxl)
    return _P["ttft_ms"] + _P["prefill_ms_per_1k_tokens"] * call["prompt_tokens"] / 1000 + _P["tpot_ms"] * call["output_tokens"]

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCES = {   # (benchmark, model or None for every other model) -> run
    ("gsm8k", None): "run-qwen-gsm8k", ("mmlu", None): "run-mmlu-humaneval", ("humaneval", None): "run-mmlu-humaneval",
    ("ifeval", "qwen2.5-7b"): "run-ifeval-alpaca-qwen", ("alpacaeval", "qwen2.5-7b"): "run-ifeval-alpaca-qwen",
    ("mtbench", "qwen2.5-7b"): "run-mtbench-qwen",
    ("ifeval", None): "run-freetext-models", ("alpacaeval", None): "run-freetext-models",
    ("mtbench", None): "run-freetext-models",
}
BENCH = ("gsm8k", "mmlu", "humaneval", "ifeval", "alpacaeval", "mtbench")
LABEL = dict(gsm8k="GSM8K", mmlu="MMLU", humaneval="HumanEval", ifeval="IFEval", alpacaeval="AlpacaEval", mtbench="MT-Bench")


def read_jsonl(path):
    with open(path) as fh:
        for line in fh:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:              # a line still being written by a running round
                pass


_runs = {}
def load(run):
    if run not in _runs:
        d = os.path.join(HERE, run)
        plan = json.load(open(os.path.join(d, "plan.json")))
        verdicts = {(v["pid"], v["digest"]): v for v in read_jsonl(os.path.join(d, "verdicts.jsonl"))}
        answers = defaultdict(list)                   # model -> honest answer calls
        for path in glob.glob(os.path.join(d, "store", "answers.*.jsonl")):
            for r in read_jsonl(path):
                if r["id"].startswith("ans:") and not r["meta"].get("malicious") and r["meta"]["pid"] in plan["benchmark"]:
                    answers[r["model"]].append(r)
        _runs[run] = (plan, verdicts, answers)
    return _runs[run]


def pct(xs):
    return round(100 * sum(xs) / len(xs), 1) if xs else None


def mean(xs, nd=1):
    return round(st.mean(xs), nd) if xs else None


def q(xs, p):
    return round(sorted(xs)[min(len(xs) - 1, int(p * len(xs)))], 0) if xs else None


def collect():
    acc, lat = {}, {}
    for b in BENCH:
        for m in MIXED:
            run = SOURCES.get((b, m)) or SOURCES[(b, None)]
            plan, verdicts, answers = load(run)
            calls = [c for c in answers.get(m, []) if plan["benchmark"][c["meta"]["pid"]] == b]
            if not calls:
                continue
            v = [verdicts.get((c["meta"]["pid"], text_digest(c["text"]))) for c in calls]
            graded = [x for x in v if x is not None]
            a = dict(run=run, n=len(calls), graded=len(graded), right=pct([bool(x["correct"]) for x in graded]))
            if b in ("gsm8k", "mmlu"):
                a["misformatted"] = pct([x.get("extracted") in (None, "") for x in graded])
            if b in ("ifeval", "alpacaeval", "mtbench"):
                a["score"] = mean([x["score"] for x in graded if x.get("score") is not None], 3 if b != "mtbench" else 2)
                a["chars"] = mean([len(c["text"]) for c in calls], 0)
            acc[(m, b)] = a
            ms = [run_ms(c) for c in calls]
            per = [c["batch_seconds"] / c["batch_size"] for c in calls if c.get("batch_size")]
            batches = {}
            for c in calls:
                batches.setdefault((c["at"], c["batch_seconds"]), []).append(c["output_tokens"])
            tps = [sum(t) / s for (_, s), t in batches.items() if s > 0]
            lat[(m, b)] = dict(
                n=len(calls), tp=MODELS[m]["tp"], prompt=mean([c["prompt_tokens"] for c in calls], 0),
                output=mean([c["output_tokens"] for c in calls], 0), output_p90=q([c["output_tokens"] for c in calls], .9),
                cut=pct([c.get("finish_reason") == "length" for c in calls]),
                ms_mean=mean(ms, 0), ms_median=q(ms, .5), ms_p90=q(ms, .9),
                v100_s=mean(per, 2), v100_tps=mean(tps, 0), batch=mean([c["batch_size"] for c in calls], 0))
    return acc, lat


def sheet(wb, title, header, rows, widths=None):
    ws = wb.create_sheet(title)
    ws.append(header)
    for c in ws[1]:
        c.font = Font(bold=True)
        c.alignment = Alignment(wrap_text=True, vertical="top")
    for r in rows:
        ws.append(r)
    ws.freeze_panes = "B2"
    for i, h in enumerate(header, 1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = (widths or {}).get(h, 14 if i > 1 else 18)
    return ws


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "e1_models_alone.xlsx"))
    args = ap.parse_args()
    acc, lat = collect()
    wb = Workbook()
    ws = wb.active
    ws.title = "Read me"
    lines = [
        ("E1: the ten models alone (not committees)", True),
        ("Each model's ten honest samples per problem (100 problems per benchmark; MT-Bench 80, first turn), at "
         "temperature 0.7, graded as in E1 (DECISIONS DEC-146). Liar texts are left out. No committee, ranking or rule "
         "is involved.", False),
        ("", False),
        ("Accuracy", True),
        ("GSM8K, MMLU: right % = the extracted answer equals the reference; misformatted % = no answer could be read "
         "(counted as wrong). HumanEval: pass % = the code passes every test in the sandbox.", False),
        ("IFEval: right % = every instruction followed, strict (prompt-level strict accuracy); score = share of the "
         "prompt's instructions followed, strict (instruction-level).", False),
        ("AlpacaEval 2.0: score = win rate, the mean probability that the judge prefers the text to GPT-4 Turbo's "
         "baseline; right % = preferred (probability above 0.5). Judge: Mistral-Small-3.2-24B in place of GPT-4 Turbo; "
         "not length-controlled, so the mean length is given beside it.", False),
        ("MT-Bench: score = the judge's mean score, 1 to 10 (Mistral-Small-3.2-24B, FastChat's single-answer prompts); "
         "right % = score at least 7.", False),
        ("", False),
        ("Latency", True),
        ("Modeled ms: the time E1's replays give a call: TTFT + prefill per 1k prompt tokens + TPOT x output tokens, on "
         "the published profile llama8b-instruct-h100, the same profile for every model. Models differ here only "
         "through their prompt and output token counts.", False),
        ("V100 s per answer: measured; a batch's wall seconds divided by its size (vLLM runs a batch's calls together, "
         "so no single call's latency was recorded). It depends on the batch size and on tp: 3B and Phi-4-mini run on "
         "one V100 (tp 1), the others split over two (tp 2). V100 tokens/s: a batch's output tokens over its seconds.",
         False),
        ("Cut %: replies that reached the token limit (768 for GSM8K, MMLU, HumanEval; 1,280 IFEval and AlpacaEval; "
         "1,024 MT-Bench).", False),
        ("", False),
        ("Sources", True),
        ("GSM8K: run-qwen-gsm8k; MMLU and HumanEval: run-mmlu-humaneval; IFEval and AlpacaEval: run-ifeval-alpaca-qwen "
         "(Qwen2.5-7B) and run-freetext-models (the other nine, DEC-143); MT-Bench: run-mtbench-qwen (Qwen2.5-7B) and "
         "run-freetext-models. The 'Detail' sheet gives each cell's run and counts.", False),
    ]
    for i, (text, bold) in enumerate(lines, 1):
        c = ws.cell(i, 1, text)
        c.font = Font(bold=bold, size=13 if i == 1 else 11)
        c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.column_dimensions["A"].width = 120

    g = lambda m, b, k: (acc.get((m, b)) or {}).get(k)
    header = ["Model", "GSM8K right %", "MMLU right %", "HumanEval pass %", "IFEval right % (strict prompt)",
              "IFEval score (strict instruction)", "AlpacaEval win rate", "AlpacaEval right % (preferred)",
              "MT-Bench score (1-10)", "MT-Bench right % (>= 7)"]
    rows = [[m, g(m, "gsm8k", "right"), g(m, "mmlu", "right"), g(m, "humaneval", "right"), g(m, "ifeval", "right"),
             g(m, "ifeval", "score"), g(m, "alpacaeval", "score"), g(m, "alpacaeval", "right"),
             g(m, "mtbench", "score"), g(m, "mtbench", "right")] for m in MIXED]
    sheet(wb, "Accuracy", header, rows)

    header = ["Model", "tp (V100s)"] + [f"{LABEL[b]} {h}" for b in BENCH for h in ("modeled ms", "V100 s/answer")]
    rows = [[m, MODELS[m]["tp"]] + [(lat.get((m, b)) or {}).get(k) for b in BENCH for k in ("ms_mean", "v100_s")]
            for m in MIXED]
    sheet(wb, "Latency", header, rows)

    header = ["Model", "Benchmark", "Run", "Answers", "Graded", "Right %", "Misformatted %", "Score", "Mean chars",
              "tp", "Prompt tokens", "Output tokens", "Output tokens p90", "Cut %", "Modeled ms mean",
              "Modeled ms median", "Modeled ms p90", "V100 s/answer", "V100 tokens/s", "Batch size"]
    rows = []
    for m in MIXED:
        for b in BENCH:
            a, l = acc.get((m, b)), lat.get((m, b))
            if not a:
                continue
            rows.append([m, LABEL[b], a["run"], a["n"], a["graded"], a["right"], a.get("misformatted"), a.get("score"),
                         a.get("chars"), l["tp"], l["prompt"], l["output"], l["output_p90"], l["cut"], l["ms_mean"],
                         l["ms_median"], l["ms_p90"], l["v100_s"], l["v100_tps"], l["batch"]])
    sheet(wb, "Detail", header, rows, {"Run": 24})
    wb.save(args.out)
    print(f"wrote {args.out}")
    for r in rows:
        print(*r[:9], r[14], r[17], sep="\t")


if __name__ == "__main__":
    main()
