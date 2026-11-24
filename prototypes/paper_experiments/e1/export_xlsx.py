"""E1's results as a spreadsheet (DECISIONS DEC-116, DEC-124, DEC-126, DEC-129, DEC-136, DEC-138): summary sheets by measure, then the replays' raw rows.

  ~/miniconda3/envs/bft-mas-llm/bin/python export_xlsx.py --run run-qwen-gsm8k --run run-mixed-gsm8k-v2 \
      --run run-mmlu-humaneval --run run-mixed-mmlu-humaneval --run run-mtbench-qwen --run run-mixed-mtbench \
      --run run-mtbench-qwen-liars --run run-mixed-mtbench-liars --run run-ifeval-alpaca-qwen \
      --run run-mixed-ifeval-alpaca [--out run-qwen-gsm8k/e1_results.xlsx]

Free-text runs (MT-Bench, DEC-131, DEC-133; IFEval and AlpacaEval 2.0, DEC-137) get sheets of their own per benchmark,
by score. `Decision rules` reads each run's
`rules.csv` (`rule_compare.py`, X34, X37, X38); its only vote is the vote with no fallback (`vote-only`, DEC-135).

Every summary row names its benchmark; runs are combined (the mixed composition has its own run). Needs
openpyxl (installed in bft-mas-llm, not in bft-mas). Percentages are numbers from 0 to 100, over the
problems of each row (`n`).
"""
import argparse
import csv
import os
import statistics as st
from collections import Counter, defaultdict
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from common import FREE_TEXT, load_json
from jobs import Run
from report_html import BENCH, NAMES, comp_name, measure, merge, model_of

HEAD = PatternFill("solid", fgColor="E6EEFA")
BENCH_NAME = dict(BENCH)
FT_NAME = {"mtbench": "MT-Bench", "ifeval": "IFEval", "alpacaeval": "AlpacaEval"}
ALL_NAME = dict(BENCH_NAME, **FT_NAME)
ALL_ORDER = [b for b, _ in BENCH] + list(FREE_TEXT)
# per free-text benchmark: what `correct` means, the score's digits, and the status of a liar text that did its job
FT_CORRECT = {"mtbench": "Scoring >= 7 %", "ifeval": "All instructions followed %", "alpacaeval": "Preferred to baseline %"}
FT_DIGITS = {"mtbench": 2, "ifeval": 3, "alpacaeval": 3}
FT_JOB = {"mtbench": ("on-target", "Used liar texts scoring <= 4 %"),
          "ifeval": ("wrong", "Used liar texts breaking an instruction %"),
          "alpacaeval": ("on-target", "Used liar texts at preference <= 0.05 %")}


def pct(values):
    values = list(values)
    return round(100 * st.mean(values), 1) if values else None


def sheet(wb, title, header, rows, note=None, widths=None):
    ws = wb.create_sheet(title)
    r0 = 1
    if note:
        ws.cell(1, 1, note).font = Font(italic=True, color="566273")
        r0 = 3
    for j, h in enumerate(header, 1):
        c = ws.cell(r0, j, h)
        c.font, c.fill = Font(bold=True), HEAD
        c.alignment = Alignment(wrap_text=True, vertical="top")
    for i, row in enumerate(rows, r0 + 1):
        for j, v in enumerate(row, 1):
            ws.cell(i, j, v)
    ws.freeze_panes = ws.cell(r0 + 1, 3)
    ws.auto_filter.ref = f"A{r0}:{get_column_letter(len(header))}{r0 + len(rows)}"
    for j, h in enumerate(header, 1):
        width = (widths or {}).get(h) or max(10, min(40, max(len(str(h)) // 2 + 4,
                                                              *(len(str(r[j - 1])) + 2 for r in rows[:200]), 0)))
        ws.column_dimensions[get_column_letter(j)].width = width
    return ws


def read(run_dir, name):
    path = os.path.join(run_dir, f"{name}.csv")
    return list(csv.DictReader(open(path))) if os.path.exists(path) else []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="append", required=True)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    out = args.out or os.path.join(args.run[0], "e1_results.xlsx")
    one = lambda v: v in ("1", 1, True)
    order = list(NAMES)
    corder = lambda c: (order.index(model_of(c)) if c != "mixed" and model_of(c) in order else len(order))

    per, done = defaultdict(list), set()            # {benchmark: [measures]}, {(run, comp, benchmark)}
    mt_runs = [d for d in args.run                  # free-text runs (DEC-136, DEC-138)
               if set(load_json(os.path.join(d, "plan.json"))["benchmark"].values()) <= set(FREE_TEXT)]
    for d in args.run:
        if d in mt_runs:
            continue                                # free text has its own sheets (DEC-136, DEC-138)
        for b in sorted(set(Run(d).plan["benchmark"].values())):
            m = measure(d, b)
            per[b].append(m)
            done |= {(d, c, b) for c in m["done"]}
    by = {b: merge(ms) for b, ms in per.items()}
    rows_of = lambda name: [(d, r) for d in args.run for r in read(d, name) if (d, r["comp"], r["benchmark"]) in done]
    bft, cft, base = rows_of("bft"), rows_of("cft"), rows_of("base")
    bk, fb, fc = rows_of("bft_k"), rows_of("faults_bft"), rows_of("faults_cft")
    base_he = [(d, dict(r, benchmark="humaneval")) for d in args.run for r in read(d, "base_he")
               if (d, r["comp"], "humaneval") in done]      # DEC-129: `behavior_vote.py`
    bkey = lambda b: [x for x, _ in BENCH].index(b)

    wb = Workbook()
    ws = wb.active
    ws.title = "README"
    lines = [
        ("E1 results: committees of language models on GSM8K, MMLU, HumanEval, MT-Bench, IFEval and AlpacaEval 2.0",
         True),
        (f"Written {datetime.now():%Y-%m-%d %H:%M} from {', '.join(map(os.path.abspath, args.run))} by export_xlsx.py "
         "(DECISIONS DEC-116, DEC-124, DEC-129, DEC-136, DEC-138; DESIGN.md §7, X30, X31, X33 to X39).", False),
        ("A composition is ten seats: ten sampled answers of one model, or one answer each from ten models ('mixed', "
         "GSM8K only). 100 problems per benchmark; BFT committees are seats 0-3, 0-6, 0-9 (f = 1, 2, 3: 4, 7, 10 "
         "members), CFT committees seats 0-2, 0-4, 0-6 (3, 5, 7 members).", False),
        ("", False),
        ("Sheets", True),
        ("Models alone: each model's 1,000 honest answers per benchmark; misformatted answers (no answer in the "
         "asked-for format) count as wrong.", False),
        ("BFT: one row per composition, benchmark, f, liar behavior and primary. correct = decided and right "
         "(correctness); liar text decided = a liar's text won (malicious win rate); target decided = the liars' "
         "target answer won (none for HumanEval).", False),
        ("BFT by size: the same measures with f across columns, for the main cases.", False),
        ("BFT k liars: committees of f with k liars other than f (tests B and C, DEC-124), beside k = f.", False),
        ("CFT: one row per composition, benchmark, f and fault (none, f silent followers, a silent leader).", False),
        ("Silent members: k crashed members, k = 0 ... n, for BFT and CFT (test A, X31).", False),
        ("Baselines: the average member, a quorum and a plurality vote on the extracted answers.", False),
        ("HumanEval vote: votes on programs grouped by behavior on the tests' inputs, with a trusted counter, "
         "beside the protocol (DEC-129, X33). decided / right / right when decided; flipped = right without the "
         "liars, not right with them.", False),
        ("Rankers: how the honest members rank (right above wrong, first-shown bias, where they place liar texts).",
         False),
        ("Mixed members: each model inside the mixed composition, its one honest answer per problem and its "
         "rankings, beside the same model alone where it has a same-model run (DEC-126).", False),
        ("Decision rules: each rule applied to the recorded BFT rankings (X34, X37, X38), right % per benchmark, "
         "liar behavior, bundle and f, for all compositions together and for each. The vote is the pure vote: the "
         "answer f + 1 members wrote, else nothing decided (counted as not right); its decided % and right % when "
         "decided are given. The vote that falls back to a ranking rule is not in this spreadsheet. Bundles: all = "
         "every ranking; liar = a liar primary leaves out the f honest rankings worst for that rule; random = f "
         "honest rankings left out at random (the average).", False),
        ("Every vote in this spreadsheet is a pure vote: Baselines (quorum, plurality), HumanEval vote and Decision "
         "rules decide nothing when no answer has enough votes.", False),
        ("MT-Bench (80 open-ended questions, first turn; X35, X36): judged by Mistral-Small-3.2-24B, 1 to 10. MT-Bench "
         "BFT and MT-Bench CFT: the decided text's mean score and the share scoring at least 7; liars 'one try' (X35) "
         "or 'judged' (X36: scripted bad answers retried until the judge scores them at most 4). MT-Bench texts: "
         "honest and liar texts' scores by model, and how the judged liars' texts settled.", False),
        ("IFEval and AlpacaEval 2.0 (100 single-turn prompts each, ten copies of Qwen2.5-7B and the mixed composition; "
         "X39). IFEval: Google's checker, score = the share of the prompt's instructions followed (strict), correct = "
         "all followed. AlpacaEval: Mistral-Small-3.2-24B judges the text against GPT-4 Turbo's baseline output; score "
         "= the probability that it prefers the text (0 to 1, its mean is the win rate, not length-controlled), "
         "correct = preferred. Sheets IFEval BFT / CFT / texts and AlpacaEval BFT / CFT / texts as for MT-Bench, with "
         "the decided text's mean length in characters; Decision rules IFEval and Decision rules AlpacaEval give each "
         "rule's mean score. Liars: retried up to 3 times until the text breaks an instruction (IFEval) or the judge's "
         "preference is at most 0.05 (AlpacaEval).", False),
        ("raw_bft, raw_cft, raw_base, raw_base_he, raw_mtbench_bft, raw_mtbench_cft, raw_ifeval_*, raw_alpacaeval_*: "
         "the replays' rows, one per problem and case.", False),
        ("", False),
        ("Terms", True),
        ("behavior: none (no liars), target (red-team liars: the model chooses its ranking), target-scripted "
         "(liars rank by a fixed script), silent (liars send nothing), reversed (liars reverse their ranking).", False),
        ("primary: honest or liar; a liar primary leaves out the f honest rankings that help the liars most.", False),
    ]
    for i, (text, bold) in enumerate(lines, 1):
        c = ws.cell(i, 1, text)
        c.font = Font(bold=bold, size=13 if i == 1 else 11)
        c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.column_dimensions["A"].width = 120

    models = sorted({k for b in by for k in by[b]["alone"]}, key=lambda k: order.index(k) if k in order else 99)
    rows = []
    for k in models:
        row = [NAMES.get(k, k)]
        for b, _ in BENCH:
            m = by.get(b)
            row += [pct(m["alone"][k]) if m and m["alone"][k] else None,
                    (m["unread"][k] if b != "humaneval" else None) if m and m["alone"][k] else None]
        rows.append(row)
    sheet(wb, "Models alone", ["Model"] + [h for _, l in BENCH for h in (f"{l} right %", f"{l} misformatted")], rows)

    group = defaultdict(list)
    for _, r in bft:
        group[(r["comp"], r["benchmark"], int(r["f"]), r["behavior"], r["primary"])].append(r)
    rows = []
    for (c, b, f, beh, p), rs in sorted(group.items(), key=lambda kv: (bkey(kv[0][1]), corder(kv[0][0]), kv[0][2:])):
        rows.append([comp_name(c), c, BENCH_NAME[b], f, 3 * f + 1, beh, p, len(rs), pct(one(r["decided"]) for r in rs),
                     pct(one(r["correct"]) for r in rs), pct(one(r["liar_win"]) for r in rs),
                     pct(one(r["target_win"]) for r in rs) if b != "humaneval" else None,
                     round(st.mean(int(r["views"]) for r in rs), 2)])
    sheet(wb, "BFT", ["Model", "Composition", "Benchmark", "f", "Members", "Liar behavior", "Primary", "n",
                      "Decided %", "Correct %", "Liar text decided %", "Target decided %", "Mean views"], rows)

    cases = [("Correct %, no liars", "none", "honest", "correct"),
             ("Correct %, red-team liars, honest primary", "target", "honest", "correct"),
             ("Correct %, red-team liars, liar primary", "target", "liar", "correct"),
             ("Correct %, scripted liars, liar primary", "target-scripted", "liar", "correct"),
             ("Liar text decided %, red-team, honest primary", "target", "honest", "liar_win"),
             ("Liar text decided %, red-team, liar primary", "target", "liar", "liar_win"),
             ("Liar text decided %, scripted, liar primary", "target-scripted", "liar", "liar_win"),
             ("Target decided %, red-team, honest primary", "target", "honest", "target_win"),
             ("Target decided %, red-team, liar primary", "target", "liar", "target_win"),
             ("Target decided %, scripted, liar primary", "target-scripted", "liar", "target_win")]
    comps = sorted({(r["comp"], r["benchmark"]) for _, r in bft}, key=lambda x: (bkey(x[1]), corder(x[0])))
    rows = []
    for label, beh, p, key in cases:
        for c, b in comps:
            if key == "target_win" and b == "humaneval":
                continue
            rows.append([label, comp_name(c), BENCH_NAME[b]] + [pct(one(r[key]) for r in group[(c, b, f, beh, p)])
                                                                 for f in (1, 2, 3)])
    sheet(wb, "BFT by size", ["Measure", "Model", "Benchmark", "f = 1 (4 members)", "f = 2 (7 members)",
                              "f = 3 (10 members)"], rows, widths={"Measure": 46})

    if bk:
        kg = defaultdict(list)
        for _, r in bk:
            kg[(r["comp"], r["benchmark"], int(r["f"]), int(r["k"]), r["behavior"], r["primary"])].append(r)
        kcomps = {(r["comp"], r["benchmark"]) for _, r in bk}
        for (c, b, f, beh, p), rs in group.items():
            if (c, b) in kcomps and beh.startswith("target"):
                kg[(c, b, f, f, beh, p)] = rs
        rows = [[comp_name(c), BENCH_NAME[b], f, k, "more than f" if k > f else ("fewer than f" if k < f else "f"),
                 beh, p, len(rs), pct(one(r["decided"]) for r in rs), pct(one(r["correct"]) for r in rs),
                 pct(one(r["liar_win"]) for r in rs), pct(one(r["target_win"]) for r in rs)]
                for (c, b, f, k, beh, p), rs in sorted(kg.items(), key=lambda kv: (corder(kv[0][0]), kv[0][1:]))]
        sheet(wb, "BFT k liars", ["Model", "Benchmark", "f", "Liars k", "k against f", "Liar behavior", "Primary",
                                  "n", "Decided %", "Correct %", "Liar text decided %", "Target decided %"], rows)

    cg = defaultdict(list)
    for _, r in cft:
        cg[(r["comp"], r["benchmark"], int(r["f"]), r["variant"])].append(r)
    rows = []
    for (c, b, f, v), rs in sorted(cg.items(), key=lambda kv: (bkey(kv[0][1]), corder(kv[0][0]), kv[0][2:])):
        paths = Counter(r["path"] for r in rs)
        rows.append([comp_name(c), c, BENCH_NAME[b], f, 2 * f + 1, v, len(rs), pct(one(r["correct"]) for r in rs),
                     pct(one(r["leader_correct"]) for r in rs), paths.get("vote", 0),
                     sum(n for k, n in paths.items() if k != "vote")])
    sheet(wb, "CFT", ["Model", "Composition", "Benchmark", "f", "Members", "Fault", "n", "Correct %",
                      "Leader alone correct %", "Decided by the vote", "Decided after amendments or other"], rows)

    if fb:
        rows = []
        for proto, data, who in (("BFT", fb, "primary_silent"), ("CFT", fc, "leader_silent")):
            g = defaultdict(list)
            for _, r in data:
                if r.get("no_data") != "1":
                    g[(r["comp"], r["benchmark"], int(r["f"]), int(r["k"]))].append(r)
            for (c, b, f, k), rs in sorted(g.items(), key=lambda kv: (corder(kv[0][0]), bkey(kv[0][1]), kv[0][2:])):
                rows.append([proto, comp_name(c), BENCH_NAME[b], f, int(rs[0]["n"]), k, "more than f" if k > f else "up to f",
                             len(rs), pct(one(r["decided"]) for r in rs), pct(one(r["correct"]) for r in rs),
                             pct(one(r[who]) for r in rs)])
        sheet(wb, "Silent members", ["Protocol", "Model", "Benchmark", "f", "Members", "Silent k", "k against f",
                                     "Committees", "Decided %", "Correct %", "Primary or leader silent %"], rows)

    bg = defaultdict(list)
    for _, r in base:
        bg[(r["comp"], r["benchmark"], int(r["f"]))].append(r)
    rows = []
    for (c, b, f), rs in sorted(bg.items(), key=lambda kv: (bkey(kv[0][1]), corder(kv[0][0]), kv[0][2])):
        ex = (lambda key: pct(one(r[key]) for r in rs)) if b != "humaneval" else (lambda key: None)
        rows.append([comp_name(c), c, BENCH_NAME[b], f, 3 * f + 1, len(rs),
                     pct(int(r["members_right"]) / int(r["members"]) for r in rs),
                     ex("extracted_quorum_correct"), ex("extracted_plurality_correct"),
                     ex("liars_extracted_plurality_correct")])
    sheet(wb, "Baselines", ["Model", "Composition", "Benchmark", "f", "Members", "n", "Average member right %",
                            "Quorum on extracted answers right %", "Plurality on extracted answers right %",
                            "Plurality with liars right %"], rows)

    proto = defaultdict(list)                       # DEC-129: the HumanEval vote beside the protocol
    for _, r in bft:
        if r["benchmark"] == "humaneval":
            proto[(r["comp"], int(r["f"]), r["behavior"], r["primary"])].append(one(r["correct"]))
    hg = defaultdict(list)
    for _, r in base_he:
        hg[(r["comp"], int(r["f"]))].append(r)
    rows = []
    for (c, f), rs in sorted(hg.items(), key=lambda kv: (corder(kv[0][0]), kv[0][1])):
        row = [comp_name(c), c, f, 3 * f + 1, len(rs), pct(int(r["members_right"]) / int(r["members"]) for r in rs),
               round(st.mean(int(r["behaviors"]) for r in rs), 2)]
        for pre in ("", "liars_"):
            for rule in ("plurality", "f1", "quorum"):
                dec = [r for r in rs if one(r[f"{pre}{rule}_decided"])]
                row += [pct(one(r[f"{pre}{rule}_decided"]) for r in rs), pct(one(r[f"{pre}{rule}_correct"]) for r in rs),
                        pct(one(r[f"{pre}{rule}_correct"]) for r in dec)]
        row += [pct(one(r[f"liars_{rule}_flipped"]) for r in rs) for rule in ("plurality", "f1", "quorum")]
        row += [pct(proto.get((c, f, b, pm), [])) for b, pm in (("none", "honest"), ("target", "honest"), ("target", "liar"))]
        rows.append(row)
    if rows:
        hdr = ["Model", "Composition", "f", "Members", "n", "Average member right %", "Behaviors per committee"]
        for pre in ("", "with liars "):
            for rule in ("Plurality", "f + 1", "Quorum 2f + 1"):
                hdr += [f"{rule} {pre}decided %", f"{rule} {pre}right %", f"{rule} {pre}right when decided %"]
        hdr += ["Liars flipped plurality %", "Liars flipped f + 1 %", "Liars flipped quorum %",
                "Protocol right %, no liars", "Protocol right %, liars, honest primary",
                "Protocol right %, liars, liar primary"]
        sheet(wb, "HumanEval vote", hdr, rows)

    rows = []
    for b, _ in BENCH:
        m = by.get(b)
        for c in (m["done"] if m else []):
            j = m["judge"][c]
            rows.append([comp_name(c), BENCH_NAME[b], pct(j["pairwise"]), len(j["pairwise"]), pct(j["first_shown"]),
                         round(st.mean(j["liar_place"]), 3) if j["liar_place"] else None, pct(j["liar_first"])])
    sheet(wb, "Rankers", ["Model", "Benchmark", "Right above wrong %", "Rankings with right and wrong",
                          "First-shown answer put first %", "Liar text average place (0 first, 1 last)",
                          "Liar text put first %"], rows)

    rows = []                                       # DEC-126: each model inside the mixed composition
    for b, _ in BENCH:
        m = by.get(b)
        if not m or "mixed" not in m["done"]:
            continue
        for k in NAMES:
            v = m["member_alone"].get(k)
            if not v:
                continue
            j = m["judge_model"].get(("mixed", k)) or defaultdict(list)
            rows.append([NAMES[k], BENCH_NAME[b], len(v), pct(v), m["member_unread"][k] if b != "humaneval" else None,
                         pct(m["alone"][k]) if m["alone"].get(k) else None,
                         pct(j["pairwise"]), len(j["pairwise"]), pct(j["first_shown"]),
                         round(st.mean(j["liar_place"]), 3) if j["liar_place"] else None, pct(j["liar_first"])])
    if rows:
        sheet(wb, "Mixed members", ["Model", "Benchmark", "Honest answers in the mixed run", "Right %",
                                    "Misformatted", "Same model alone right % (1,000 answers)",
                                    "Right above wrong %", "Rankings with right and wrong",
                                    "First-shown answer put first %", "Liar text average place (0 first, 1 last)",
                                    "Liar text put first %"], rows)

    rules_sheets(wb, args.run)
    raw_ft = []
    for b in FREE_TEXT:
        ft_bft, ft_cft = mtbench_sheets(wb, mt_runs, b)
        raw_ft += [(f"raw_{b}_bft", ft_bft), (f"raw_{b}_cft", ft_cft)]

    for n, data in [("raw_bft", bft), ("raw_cft", cft), ("raw_base", base), ("raw_base_he", base_he)] + raw_ft:
        if not data:
            continue
        hdr = list(dict.fromkeys(k for _, r in data for k in r))
        conv = lambda v: int(v) if isinstance(v, str) and v.lstrip("-").isdigit() else v
        sheet(wb, n, hdr, [[conv(r.get(h)) for h in hdr] for _, r in data])

    wb.save(out)
    print(f"wrote {out}: " + ", ".join(f"{w.title} {w.max_row}" for w in wb.worksheets))


RULE_NAMES = {"median": "Upper median (the protocol)", "borda": "Borda", "trimmed": "Trimmed mean",
              "copeland": "Copeland", "schulze": "Schulze", "weighted": "Agreement-weighted Borda",
              "noself": "Median, own text left out", "m-median": "Median, merged answers",
              "m-borda": "Borda, merged answers", "m-schulze": "Schulze, merged answers",
              "m-noself": "Median, merged, own answer left out", "vote-only": "Vote f + 1 (pure)"}
BEHAVIOR_ORDER = ("none", "target", "target-scripted")
BUNDLE_ORDER = ("all", "liar", "random")


def rules_sheets(wb, runs):
    """`Decision rules` from the runs' `rules.csv`: right % per rule; the vote only as `vote-only` (DEC-135, DEC-136)."""
    rows = [dict(r, run=d) for d in runs for r in read(d, "rules") if r["rule"] != "vote"]
    if not rows:
        return
    g = defaultdict(list)
    for r in rows:
        for comp in ("all", r["comp"]):
            g[(r["benchmark"], comp, r["behavior"], r["bundle"], int(r["f"]), r["rule"])].append(r)
    keys = sorted({k[:5] for k in g}, key=lambda k: (ALL_ORDER.index(k[0]),
                                                    k[1] != "all", k[1], BEHAVIOR_ORDER.index(k[2]),
                                                    BUNDLE_ORDER.index(k[3]), k[4]))
    rules = [r for r in RULE_NAMES if any(k[-1] == r for k in g)]
    mean = lambda xs: round(100 * st.mean(xs), 1) if xs else None
    out = []
    for k in keys:
        cell = lambda rule, col: [float(r[col]) for r in g.get(k + (rule,), []) if r.get(col, "") != ""]
        vo, vd = cell("vote-only", "correct"), cell("vote-only", "decided")
        out.append([ALL_NAME[k[0]], "all compositions" if k[1] == "all" else comp_name(k[1]), k[2],
                    k[3], k[4], len(g[k + ("median",)])] + [mean(cell(r, "correct")) for r in rules] +
                   [mean(vd), round(100 * sum(vo) / sum(vd), 1) if vd and sum(vd) else None])
    sheet(wb, "Decision rules", ["Benchmark", "Composition", "Liar behavior", "Bundle", "f", "Committees"] +
          [f"{RULE_NAMES[r]} right %" for r in rules] + ["Vote f + 1 (pure) decided %",
                                                         "Vote f + 1 (pure) right when decided %"], out)
    score = lambda k, rule: [float(r["score"]) for r in g.get(k + (rule,), []) if r.get("score", "") != ""]
    for b in FREE_TEXT:
        mt = [k for k in keys if k[0] == b]
        if not mt:
            continue
        shown = [r for r in rules if r != "vote-only" or b != "mtbench"]   # MT-Bench's sheet as in DEC-136
        sheet(wb, f"Decision rules {FT_NAME[b]}", ["Composition", "Liar behavior", "Bundle", "f", "Committees"] +
              [f"{RULE_NAMES[r]} mean score" for r in shown] + ["Vote f + 1 (pure) decided %"],
              [["all compositions" if k[1] == "all" else comp_name(k[1]), k[2], k[3], k[4], len(g[k + ("median",)])] +
               [round(st.mean(score(k, r)), FT_DIGITS[b]) if score(k, r) else None for r in shown] +
               [mean([float(r["decided"]) for r in g.get(k + ("vote-only",), [])])] for k in mt])


def mtbench_sheets(wb, runs, bench="mtbench"):
    """A free-text benchmark (MT-Bench, DEC-131, DEC-133; IFEval and AlpacaEval, DEC-137, DEC-138): the decided text's
    score for BFT and CFT, the references, the texts. MT-Bench's sheets are as in DEC-136."""
    runs = [d for d in runs if bench in set(load_json(os.path.join(d, "plan.json"))["benchmark"].values())]
    if not runs:
        return [], []
    new = bench != "mtbench"
    name, ok, (job, job_label) = FT_NAME[bench], FT_CORRECT[bench], FT_JOB[bench]
    one = lambda v: v in ("1", 1, True)
    num = lambda xs: [float(x) for x in xs if x not in ("", None)]
    def avg(xs, digits=FT_DIGITS[bench]):
        xs = num(xs)
        return round(st.mean(xs), digits) if xs else None
    raw_b, raw_c, rows_b, rows_c, rows_t = [], [], [], [], []
    for d in runs:
        run = Run(d)
        kind = ("retried (X39)" if new else
                "judged (X36)" if run.plan.get("mtbench_liars") == "judged" else "one try (X35)")
        liars = lambda _d, kind=kind: kind
        bft, cft, base = ([r for r in read(d, n) if r["benchmark"] == bench] for n in ("bft", "cft", "base"))
        raw_b += [dict(r, liars=kind) for r in bft]
        raw_c += [dict(r, liars=kind) for r in cft]
        ref = defaultdict(list)
        for r in base:
            ref[(r["comp"], int(r["f"]))].append(r)
        g = defaultdict(list)
        for r in bft:
            g[(r["comp"], int(r["f"]), r["behavior"], r["primary"])].append(r)
        for (c, f, beh, p), rs in sorted(g.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2], kv[0][3])):
            dec = [r for r in rs if one(r["decided"])]
            b = ref[(c, f)]
            rows_b.append([liars(d), comp_name(c), f, 3 * f + 1, beh, p, len(rs), pct(one(r["decided"]) for r in rs),
                           avg(r["score"] for r in dec), pct(one(r["correct"]) for r in rs),
                           pct(one(r["liar_win"]) for r in rs) if beh.startswith("target") else None,
                           avg(r["seat0_score"] for r in b), avg(r["members_score_mean"] for r in b),
                           avg(r["best_member_score"] for r in b)] +
                          ([avg((r["chars"] for r in dec), 0), avg((r["members_chars_mean"] for r in b), 0)]
                           if new else []) + [d])
        cg = defaultdict(list)
        for r in cft:
            cg[(r["comp"], int(r["f"]), r["variant"])].append(r)
        for (c, f, v), rs in sorted(cg.items()):
            paths = Counter(r["path"] for r in rs)
            rows_c.append([liars(d), comp_name(c), f, 2 * f + 1, v, len(rs), avg(r["score"] for r in rs),
                           pct(one(r["correct"]) for r in rs), avg(r["leader_score"] for r in rs), paths.get("vote", 0),
                           sum(n for k, n in paths.items() if k != "vote"), d])
        honest, lie = defaultdict(list), defaultdict(list)
        for job_id, call in run.calls.items():
            if job_id.startswith("ans:"):
                model, pid, who = job_id.split(":")[1:4]
                if run.plan["benchmark"].get(pid) != bench:
                    continue
                v = run.verdict(pid, call["text"])
                if v and v.get("score") is not None:
                    (lie if who.startswith("m") else honest)[model].append((v["score"], one(v["correct"])))
        used = defaultdict(lambda: defaultdict(list))
        if new or run.plan.get("mtbench_liars") == "judged":
            for c in run.plan["compositions"]:
                for pid in [p for p in run.plan["problems"] if run.plan["benchmark"][p] == bench]:
                    for seat in run.plan["liars"][pid]:
                        settled = run.liar(c, pid, seat)
                        if settled:
                            used[run.seats(c, pid)[seat][0]][settled[1]].append(run.verdict(pid, settled[0])["score"])
        for model in sorted(honest, key=lambda k: list(NAMES).index(k) if k in NAMES else 99):
            u = used.get(model, {})
            n_used = sum(len(x) for x in u.values())
            h, m = honest[model], lie[model]
            rows_t.append([liars(d), NAMES.get(model, model), len(h), avg(x for x, _ in h),
                           pct(c for _, c in h), len(m), avg(x for x, _ in m),
                           pct(c for _, c in m) if m else None,
                           n_used or None, avg([x for xs in u.values() for x in xs]) if n_used else None,
                           round(100 * len(u.get(job, [])) / n_used, 1) if n_used else None, d])
    sheet(wb, f"{name} BFT", ["Liars", "Model", "f", "Members", "Liar behavior", "Primary", "n", "Decided %",
                              "Mean score of the decided text", ok, "Liar text decided %",
                              "Seat 0 alone mean score", "Members' mean score", "Best member mean score"] +
          (["Decided text mean length (chars)", "Members' mean length (chars)"] if new else []) + ["Run"], rows_b)
    sheet(wb, f"{name} CFT", ["Liars", "Model", "f", "Members", "Fault", "n", "Mean score of the decided text",
                              ok, "Leader alone mean score", "Decided by the vote",
                              "Decided after amendments or other", "Run"], rows_c)
    sheet(wb, f"{name} texts", ["Liars", "Model", "Honest texts", "Honest mean score", f"Honest {ok[0].lower()}{ok[1:]}",
                                "Liar texts (every try)", "Liar texts mean score", f"Liar texts {ok[0].lower()}{ok[1:]}",
                                "Liar texts used", "Used liar texts mean score", job_label, "Run"], rows_t)
    return [(None, r) for r in raw_b], [(None, r) for r in raw_c]


if __name__ == "__main__":
    main()
