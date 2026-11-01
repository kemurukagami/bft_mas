"""E1's results as a spreadsheet (DECISIONS DEC-116, DEC-124, DEC-126): summary sheets by measure, then the replays' raw rows.

  ~/miniconda3/envs/bft-mas-llm/bin/python export_xlsx.py --run run-qwen-gsm8k --run run-mixed-gsm8k-v2 \
      --run run-mmlu-humaneval [--out run-qwen-gsm8k/e1_results.xlsx]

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

from jobs import Run
from report_html import BENCH, NAMES, comp_name, measure, merge, model_of

HEAD = PatternFill("solid", fgColor="E6EEFA")
BENCH_NAME = dict(BENCH)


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
                                                              *(len(str(r[j - 1])) + 2 for r in rows[:200]))))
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
    for d in args.run:
        for b in sorted(set(Run(d).plan["benchmark"].values())):
            m = measure(d, b)
            per[b].append(m)
            done |= {(d, c, b) for c in m["done"]}
    by = {b: merge(ms) for b, ms in per.items()}
    rows_of = lambda name: [(d, r) for d in args.run for r in read(d, name) if (d, r["comp"], r["benchmark"]) in done]
    bft, cft, base = rows_of("bft"), rows_of("cft"), rows_of("base")
    bk, fb, fc = rows_of("bft_k"), rows_of("faults_bft"), rows_of("faults_cft")
    bkey = lambda b: [x for x, _ in BENCH].index(b)

    wb = Workbook()
    ws = wb.active
    ws.title = "README"
    lines = [
        ("E1 results: committees of language models on GSM8K, MMLU and HumanEval", True),
        (f"Written {datetime.now():%Y-%m-%d %H:%M} from {', '.join(map(os.path.abspath, args.run))} by export_xlsx.py "
         "(DECISIONS DEC-116, DEC-124; DESIGN.md §7, X30 and X31).", False),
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
        ("Rankers: how the honest members rank (right above wrong, first-shown bias, where they place liar texts).",
         False),
        ("Mixed members: each model inside the mixed composition, its one honest answer per problem and its "
         "rankings, beside the same model alone where it has a same-model run (DEC-126).", False),
        ("raw_bft, raw_cft, raw_base: the replays' rows, one per problem and case.", False),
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

    for n, data in (("raw_bft", bft), ("raw_cft", cft), ("raw_base", base)):
        hdr = list(dict.fromkeys(k for _, r in data for k in r))
        conv = lambda v: int(v) if isinstance(v, str) and v.lstrip("-").isdigit() else v
        sheet(wb, n, hdr, [[conv(r.get(h)) for h in hdr] for _, r in data])

    wb.save(out)
    print(f"wrote {out}: " + ", ".join(f"{w.title} {w.max_row}" for w in wb.worksheets))


if __name__ == "__main__":
    main()
