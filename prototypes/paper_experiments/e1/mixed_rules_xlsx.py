"""E1: the mixed committee and the ten one-model committees under nine decision rules, on all six benchmarks
(DECISIONS DEC-149, DEC-150, DEC-156), and the mixed committee under DEC-157's ballot rules (DEC-158).

Reads the per-committee rows of the rule comparison (rule_compare's columns: comp, pid, benchmark, f, behavior,
rule, bundle, correct, liar_win, score, decided), written by the positional-rules prototype:
  mixed: mixed-gsm8k.csv (run-mixed-gsm8k-v2), mixed-mmlu-humaneval.csv (run-mixed-mmlu-humaneval),
         mixed-ifeval-alpaca.csv (run-mixed-ifeval-alpaca), mixed-mtbench.csv (run-mixed-mtbench-liars);
  one model: qwen-gsm8k.csv (run-qwen-gsm8k), mmlu-humaneval.csv (run-mmlu-humaneval), qwen-ifeval-alpaca.csv
         (run-ifeval-alpaca-qwen), qwen-mtbench.csv (run-mtbench-qwen-liars), models-freetext.csv (run-freetext-models).
The "Protocol replay" sheet reads the protocol replays of the same runs (replay.py: `bft.csv`, and
`bft_broadcast*.csv` for the protocol with rankings to every member, DEC-153). The Mixed sheets' three "(ballot)" rows read
ballot_rules.py's `ballots.csv` of run-mixed-gsm8k-v2 and run-mixed-mmlu-humaneval (approvals and tied rankings,
DEC-157; not run on free text, DEC-158).
"Ten models" is the mean over the ten one-model committees (each has the same problems, so it is also the mean of
their means).

  ~/miniconda3/envs/bft-mas-llm/bin/python mixed_rules_xlsx.py --pos-dir DIR [--runs-dir E1] [--out e1_mixed_rules.xlsx]
"""
import argparse, csv, glob, os, statistics
from collections import defaultdict

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

HERE = os.path.dirname(os.path.abspath(__file__))
FILES = ("mixed-gsm8k.csv", "mixed-mmlu-humaneval.csv", "mixed-ifeval-alpaca.csv", "mixed-mtbench.csv",
         "qwen-gsm8k.csv", "mmlu-humaneval.csv", "qwen-ifeval-alpaca.csv", "qwen-mtbench.csv", "models-freetext.csv")
COMPS = dict(mixed="Mixed", ten="Ten models", **{"same-llama-3.1-8b": "Llama-3.1-8B", "same-qwen7b": "Qwen2.5-7B",
             "same-granite-3.3-8b": "Granite-3.3-8B", "same-glm-4-9b": "GLM-4-9B", "same-phi-4-mini": "Phi-4-mini",
             "same-olmo-3-7b": "OLMo-3-7B", "same-falcon3-7b": "Falcon3-7B", "same-internlm3-8b": "InternLM3-8B",
             "same-qwen3b": "Qwen2.5-3B", "same-smollm3-3b": "SmolLM3-3B"})
MODELS10 = [c for c in COMPS if c.startswith("same-")]
BENCH = ("gsm8k", "mmlu", "humaneval", "ifeval", "alpacaeval", "mtbench")
LABEL = dict(gsm8k="GSM8K", mmlu="MMLU", humaneval="HumanEval", ifeval="IFEval", alpacaeval="AlpacaEval 2.0",
             mtbench="MT-Bench")
FREE = ("ifeval", "alpacaeval", "mtbench")
RULES = ("median", "trimmed", "weighted", "noself", "plurality", "borda", "dowdall", "veto", "vote-only")
RNAME = dict(median="median", trimmed="trimmed", weighted="weighted", noself="noself", plurality="plurality",
             borda="Borda", dowdall="Dowdall", veto="veto", **{"vote-only": "vote (no fallback)"})
CASES = (("none", "all", "No liar"), (None, "all", "All rankings"), (None, "random", "Random 2f+1"),
         (None, "liar", "Liar primary"), (None, "broadcast", "Liar primary, broadcast"))
# With rankings to every member (DEC-153) a liar primary's bundle must hold every ranking the honest members held in
# time; in the replay that is all 3f + 1, whatever the rule, so its bundle is "all" (DEC-156).
BUNDLE_OF = dict(broadcast="all")
BALLOT_RUNS = ("run-mixed-gsm8k-v2", "run-mixed-mmlu-humaneval")
BALLOT_BENCH = ("gsm8k", "mmlu", "humaneval")
BALLOT_RULES = ("approval", "median-ties", "median-ties-mid", "median", "median-mt")
BALLOT_NAMES = {"approval": "approval", "median-ties": "median, ties", "median-ties-mid": "median, ties (mid-rank)",
                "median": "median (strict)", "median-mt": "median (strict, mean-place ties)"}
RUNS = ("run-mixed-gsm8k-v2", "run-mixed-mmlu-humaneval", "run-mixed-ifeval-alpaca", "run-mixed-mtbench-liars",
        "run-qwen-gsm8k", "run-mmlu-humaneval", "run-ifeval-alpaca-qwen", "run-mtbench-qwen-liars", "run-freetext-models")
PROTO = (("none", "honest", "", "No liar"), (None, "honest", "", "Honest primary"),
         (None, "liar", "", "Liar primary, bft"), (None, "liar", "drop", "Liar primary, broadcast (drops)"),
         (None, "liar", "complete", "Liar primary, broadcast (bundles all)"))
GROUP_FILL = (PatternFill("solid", fgColor="EEF3FA"), PatternFill("solid", fgColor="FFFFFF"))
LIAR_FILL = PatternFill("solid", fgColor="FBEAEA")
BROADCAST_FILL = PatternFill("solid", fgColor="E6F4EA")
THIN = Side(style="thin", color="999999")


def load(pos_dir):
    d = defaultdict(lambda: defaultdict(list))   # (comp, bench, behavior, bundle, rule, f or 0) -> measure -> values
    for name in FILES:
        for r in csv.DictReader(open(os.path.join(pos_dir, name))):
            if r["comp"] not in COMPS or r["rule"] not in RULES:
                continue
            for comp in (r["comp"], "ten") if r["comp"] != "mixed" else ("mixed",):
              for f in (0, int(r["f"])):
                m = d[(comp, r["benchmark"], r["behavior"], r["bundle"], r["rule"], f)]
                m["correct"].append(float(r["correct"]))
                m["liar_win"].append(float(r["liar_win"]))
                m["decided"].append(float(r["decided"]))
                if r["score"] != "":
                    m["score"].append(float(r["score"]))
    return d


def load_ballots(runs_dir):
    """ballot_rules.py's rows, in load()'s keys; rules prefixed `b:` so they never meet the rule comparison's."""
    d = defaultdict(lambda: defaultdict(list))
    for run in BALLOT_RUNS:
        path = os.path.join(runs_dir, run, "ballots.csv")
        if not os.path.exists(path):
            continue
        for r in csv.DictReader(open(path)):
            for f in (0, int(r["f"])):
                m = d[(r["comp"], r["benchmark"], r["behavior"], r["bundle"], "b:" + r["rule"], f)]
                for k in ("correct", "liar_win", "decided"):
                    m[k].append(float(r[k]))
    return d


def load_protocol(runs_dir):
    """The protocol replays: (comp, bench, behavior, primary, strategy, f or 0) -> measure -> values."""
    d = defaultdict(lambda: defaultdict(list))
    for run in RUNS:
        paths = [os.path.join(runs_dir, run, "bft.csv")]
        paths += sorted(glob.glob(os.path.join(runs_dir, run, "bft_broadcast.csv")) +
                        glob.glob(os.path.join(runs_dir, run, "bft_broadcast_p[0-9].csv")))
        for path in paths:
            for r in csv.DictReader(open(path)):
                if r["comp"] not in COMPS or r["behavior"] not in ("none", "target", "target-scripted"):
                    continue
                if r.get("protocol") and r["primary"] != "liar":
                    continue                        # an honest primary decides as under bft.py (DEC-153)
                strategy = r.get("strategy", "") if r.get("protocol") else ""
                for comp in (r["comp"], "ten") if r["comp"] != "mixed" else ("mixed",):
                    for f in (0, int(r["f"])):
                        m = d[(comp, r["benchmark"], r["behavior"], r["primary"], strategy, f)]
                        for k in ("correct", "liar_win", "decided"):
                            m[k].append(float(r[k]))
                        if r.get("score", "") != "":
                            m["score"].append(float(r["score"]))
                        if r["time_ms"] != "":
                            m["time_ms"].append(float(r["time_ms"]))
                        m["views"].append(float(r["views"]))
    return d


def protocol_sheet(wb, p):
    ws = wb.create_sheet("Protocol replay")
    ws.cell(1, 1, "The protocol itself, replayed message by message (replay.py): the median rule, ties broken by the "
            "bundle's hash. Mean over f = 1, 2, 3 and the problems. 'Liar primary, bft': rankings to the primary only "
            "(bft.py); the liar primary leaves out the f honest rankings best for the liars. 'Liar primary, "
            "broadcast': rankings to every member (bft_rank_broadcast.py); 'drops': every liar that becomes primary "
            "leaves out those rankings, is refused and replaced; 'bundles all': it bundles every ranking it holds. "
            "Time: median time to the client's decision, ms. Views: mean view changes.").font = Font(italic=True)
    ws.cell(1, 1).alignment = Alignment(wrap_text=True, vertical="top")
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=12)
    ws.row_dimensions[1].height = 75
    measures = (("correct", "Right %"), ("liar_win", "Liar win %"), ("score", "Score"), ("time_ms", "Time ms"),
                ("views", "Views"))
    row = 3
    for comp in ("mixed", "ten"):
        for liars, lname in (("target", "red-team liars"), ("target-scripted", "scripted liars")):
            ws.cell(row, 1, f"{COMPS[comp]}, {lname}").font = Font(bold=True, size=12)
            row += 1
            ws.cell(row, 1, "Benchmark").font = Font(bold=True)
            ws.cell(row, 2, "Case").font = Font(bold=True)
            for j, (_, name) in enumerate(measures):
                ws.cell(row, 3 + j, name).font = Font(bold=True)
            row += 1
            for gi, b in enumerate(BENCH):
                for beh, primary, strategy, name in PROTO:
                    m = p.get((comp, b, beh or liars, primary, strategy, 0))
                    if not m:
                        continue
                    fill = (LIAR_FILL if primary == "liar" and not strategy else BROADCAST_FILL if strategy
                            else GROUP_FILL[gi % 2])
                    ws.cell(row, 1, LABEL[b]).fill = GROUP_FILL[gi % 2]
                    ws.cell(row, 2, name).fill = fill
                    for j, (k, _) in enumerate(measures):
                        xs = m.get(k)
                        v = None
                        if xs and k in ("correct", "liar_win"):
                            v = round(100 * sum(xs) / len(xs), 1)
                        elif xs and k == "score":
                            v = round(sum(xs) / len(xs), 3 if b != "mtbench" else 2)
                        elif xs and k == "time_ms":
                            v = round(statistics.median(xs))
                        elif xs:
                            v = round(sum(xs) / len(xs), 2)
                        if k == "liar_win" and beh == "none":
                            v = None
                        c = ws.cell(row, 3 + j, v)
                        c.fill = fill
                        c.number_format = {"score": "0.000" if b != "mtbench" else "0.00", "time_ms": "0",
                                           "views": "0.00"}.get(k, "0.0")
                    row += 1
            row += 1
    ws.column_dimensions["A"].width = 16
    ws.column_dimensions["B"].width = 36
    for col in "CDEFG":
        ws.column_dimensions[col].width = 11
    ws.freeze_panes = "A3"


def value(d, comp, b, beh, bundle, rule, f, measure):
    xs = d.get((comp, b, beh, BUNDLE_OF.get(bundle, bundle), rule, f), {}).get(measure)
    if not xs:
        return None
    nd = 3 if measure == "score" and b != "mtbench" else 2
    return round(100 * sum(xs) / len(xs), 1) if measure != "score" else round(sum(xs) / len(xs), nd)


def grid(wb, comp, title, note, d, measure, liars, f=0, benches=BENCH, cases=CASES, best=max, rules=RULES,
         names=RNAME):
    """Rules down, benchmarks across, the four cases under each benchmark; best per column in bold."""
    ws = wb.create_sheet(title)
    ws.cell(1, 1, f"{COMPS[comp]}. {note}").font = Font(italic=True)
    ws.cell(2, 1, "Rule").font = Font(bold=True)
    ws.merge_cells(start_row=2, start_column=1, end_row=3, end_column=1)
    col = 2
    for gi, b in enumerate(benches):
        ws.cell(2, col, LABEL[b]).font = Font(bold=True)
        ws.cell(2, col).alignment = Alignment(horizontal="center")
        ws.merge_cells(start_row=2, start_column=col, end_row=2, end_column=col + len(cases) - 1)
        for ci, (beh, bundle, name) in enumerate(cases):
            c = ws.cell(3, col + ci, name)
            c.font = Font(bold=True)
            c.alignment = Alignment(wrap_text=True, horizontal="center", vertical="top")
            vals = [value(d, comp, b, beh or liars, bundle, r, f, measure) for r in rules]
            top = best([v for v in vals if v is not None], default=None)
            for ri, v in enumerate(vals):
                cell = ws.cell(4 + ri, col + ci, v)
                cell.fill = (LIAR_FILL if bundle == "liar" else BROADCAST_FILL if bundle == "broadcast"
                             else GROUP_FILL[gi % 2])
                cell.number_format = "0.000" if measure == "score" and b != "mtbench" else (
                    "0.00" if measure == "score" else "0.0")
                if v is not None and v == top and len(set(vals)) > 1:
                    cell.font = Font(bold=True)
            ws.column_dimensions[ws.cell(3, col + ci).column_letter].width = 11
        ws.cell(3, col).border = Border(left=THIN)
        for ri in range(len(rules)):
            ws.cell(4 + ri, col).border = Border(left=THIN)
        col += len(cases)
    for ri, r in enumerate(rules):
        ws.cell(4 + ri, 1, names[r])
        if r.startswith("b:") and not rules[ri - 1].startswith("b:"):    # the ballot rules below a line (DEC-158)
            for c in range(1, col):
                ws.cell(4 + ri, c).border = Border(top=THIN, left=ws.cell(4 + ri, c).border.left)
    ws.column_dimensions["A"].width = 20 if rules is RULES else 30
    ws.row_dimensions[3].height = 30
    ws.freeze_panes = "B4"
    return ws


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pos-dir", required=True)
    ap.add_argument("--runs-dir", default=HERE)
    ap.add_argument("--out", default=os.path.join(HERE, "e1_mixed_rules.xlsx"))
    args = ap.parse_args()
    d = load(args.pos_dir)
    proto = load_protocol(args.runs_dir)
    bal = load_ballots(args.runs_dir)
    brules = tuple("b:" + r for r in BALLOT_RULES)
    bnames = {"b:" + r: n for r, n in BALLOT_NAMES.items()}
    d.update(bal)                                   # keys never collide: ballot rules carry `b:`
    # the Mixed sheets list three ballot rules under the nine (GSM8K, MMLU, HumanEval only; the strict median is the
    # median row already)
    mrules = RULES + tuple("b:" + r for r in BALLOT_RULES[:3]) if bal else RULES
    mnames = dict(RNAME, **{"b:" + r: n + " (ballot)" for r, n in BALLOT_NAMES.items()})
    wb = Workbook()
    ws = wb.active
    ws.title = "Read me"
    lines = [
        ("E1: the mixed committee and the ten one-model committees under nine decision rules (DECISIONS DEC-149, "
         "DEC-150, DEC-156)", True),
        ("Mixed: one seat per model, the ten models in turn (3f + 1 seats; f = 1, 2, 3). One-model committees: every "
         "seat the same model (its ten samples). 'Ten models' sheets: the mean over the ten one-model committees; "
         "one sheet per model after them. 100 problems per benchmark (MT-Bench 80, first turn). Every number is the "
         "mean over f = 1, 2, 3 and the problems, except on the 'f=' sheets.", False),
        ("", False),
        ("The four cases compared", True),
        ("No liar: every seat honest; the rule over all 3f + 1 rankings.", False),
        ("All rankings, Random 2f+1, Liar primary: f seats are red-team liars (they write wrong answers, and rank their "
         "team's texts first; the honest seats see them as more candidates). The rule is applied to: all 3f + 1 rankings; a random "
         "bundle of 2f + 1 (the honest rankings left out at random); or the liar primary's bundle, which leaves out "
         "the f honest rankings worst for the liars under that rule (every choice tried, per rule). The liar-primary "
         "column is shaded red.", False),
        ("Liar primary, broadcast (shaded green): the BFT protocol with every ranking sent to every member "
         "(bft_rank_broadcast.py, DEC-153). A bundle of fewer than 3f + 1 rankings is refused unless it holds every "
         "ranking an honest member held a margin before the ranking deadline, so a liar primary can no longer leave "
         "out honest rankings that arrived in time; one that tries is replaced by a view change. In the replay every "
         "ranking arrives in time, so the bundle is all 3f + 1 rankings for every rule, and this column equals 'All "
         "rankings' by construction. The 'Protocol replay' sheet has the protocol's own runs (median rule), with the "
         "time a view change costs.", False),
        ("'Scripted liars' sheets: the liars' wrong answers are written by script rather than by the model.", False),
        ("", False),
        ("The '(ballot)' rows of the Mixed sheets, below a line (DEC-157, DEC-158): two more ballots, each a model call of its own per member, on the mixed "
         "committee's GSM8K, MMLU and HumanEval only (not free text, where texts are not merged and approval ties at the "
         "top). Same committees, liars, bundles and cases as the other sheets; each member saw the candidates in its "
         "strict ranking's order. approval: each member approves any number of candidates; approvals count per answer "
         "(GSM8K's number, MMLU's letter, HumanEval's tested behavior), an answer needs f + 1, the most-approved wins, "
         "and no answer at f + 1 or a tie at the top decides nothing (counted as wrong), as the vote. Red-team liars "
         "approve their team's texts (the model, told to); scripted liars approve exactly the liar texts. median, ties: "
         "each member ranks with ties allowed ('A > B = C > D'), places by competition ranking (1, 1, 3, 4; a "
         "candidate left out gets listed + 1), the lowest upper-median place, ties by mean place then digest; "
         "mid-rank: tied places averaged (1.5, 1.5, 3, 4). Blank on IFEval, AlpacaEval and MT-Bench (not run). The "
         "'Detail' sheet also has two controls on the same rows: the strict median, equal to the median row, and the "
         "strict median with ties broken as 'median, ties'. An unreadable ballot (after a retry) approves or ranks first only the member's own text.",
         False),
        ("Honest ballots, every member honest: GSM8K: 6.76 candidates approved per ballot, 58.2% approve every "
         "candidate; precision 91.8%, recall 94.7%; tied rankings: 95.4% with a tie, 34.5% everything tied. "
         "MMLU and HumanEval: 5.06 approved, 22.0% approve all; precision 74.8%, recall 73.8%; 87.3% with a tie, "
         "6.5% everything tied (ballot_rules.py's report).", False),
        ("", False),
        ("The rules", True),
        ("Candidates: the texts listed by at least f + 1 rankings; texts agree only when identical. median: the "
         "lowest upper-median place (rank_pbft's rule). trimmed: the mean place with each candidate's f best and f "
         "worst places dropped (the median if too few). weighted: Borda with each ranking weighted by its mean Kendall agreement with the others (at least 0). noself: as "
         "median, with each ranker's own text left out of its ranking. plurality: most first places. Borda: the "
         "lowest sum of places. Dowdall: the highest sum of 1/place. veto: fewest last places (a text a ranking leaves out counts as last). vote (no fallback): "
         "a text written identically by f + 1 seats wins; otherwise the committee decides nothing, counted as wrong.",
         False),
        ("", False),
        ("Measures", True),
        ("Right %: the decided text is correct (GSM8K, MMLU: the reference answer; HumanEval: passes every test; "
         "IFEval: every instruction followed, strict; AlpacaEval 2.0: preferred to GPT-4 Turbo's baseline by the "
         "judge, Mistral-Small-3.2-24B; MT-Bench: judge score at least 7). Liar win %: the decided text is a liar's. "
         "Score (free text only): the decided text's IFEval instruction share, AlpacaEval preference probability or "
         "MT-Bench score 1 to 10, over the committees that decided. Decided %: the committees that decided a text "
         "(below 100 only for the vote). Best value of each column in bold (highest right % and score, lowest liar "
         "win %).", False),
        ("", False),
        ("Sources", True),
        ("Mixed: run-mixed-gsm8k-v2, run-mixed-mmlu-humaneval, run-mixed-ifeval-alpaca, run-mixed-mtbench-liars. "
         "One model: run-qwen-gsm8k (GSM8K), run-mmlu-humaneval (MMLU, HumanEval), run-ifeval-alpaca-qwen and "
         "run-mtbench-qwen-liars (Qwen2.5-7B's free text), run-freetext-models (the other nine's free text, "
         "DEC-143). MT-Bench with judged liars (DEC-133) everywhere. The 'Detail' sheet has every number with its "
         "committee count, filterable by committee.", False),
    ]
    for i, (text, bold) in enumerate(lines, 1):
        c = ws.cell(i, 1, text)
        c.font = Font(bold=bold, size=13 if i == 1 else 11)
        c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.column_dimensions["A"].width = 120

    mean = "Mean over f = 1, 2, 3. Red-team liars."
    for comp, short in (("mixed", "Mixed"), ("ten", "Ten")):
        kw = dict(rules=mrules, names=mnames) if comp == "mixed" else {}
        grid(wb, comp, f"{short} right %", mean + " Right %.", d, "correct", "target", **kw)
        grid(wb, comp, f"{short} liar win %", mean + " Liar win %: the decided text is a liar's.", d, "liar_win",
             "target", cases=CASES[1:], best=min, **kw)
        grid(wb, comp, f"{short} score (free text)", mean + " Mean score of the decided texts.", d, "score", "target",
             benches=FREE)
        grid(wb, comp, f"{short} decided %", mean + " Committees that decided a text.", d, "decided", "target", **kw)
        for f in (1, 2, 3):
            grid(wb, comp, f"{short} right % f={f}", f"f = {f} ({3 * f + 1} seats). Red-team liars. Right %.", d,
                 "correct", "target", f, **kw)
        grid(wb, comp, f"{short} right % scripted", "Mean over f = 1, 2, 3. Scripted liars. Right %.", d, "correct",
             "target-scripted", **kw)
        grid(wb, comp, f"{short} liar win % scripted", "Mean over f = 1, 2, 3. Scripted liars. Liar win %.", d,
             "liar_win", "target-scripted", cases=CASES[1:], best=min, **kw)
    for comp in MODELS10:
        grid(wb, comp, f"{COMPS[comp]} right %", mean + " Right %.", d, "correct", "target")

    protocol_sheet(wb, proto)

    ws = wb.create_sheet("Detail")
    header = ["Committee", "Benchmark", "Liars", "Bundle", "Rule", "f", "Committees", "Right %", "Liar win %", "Decided %", "Score"]
    ws.append(header)
    for c in ws[1]:
        c.font = Font(bold=True)
    beh_name = {"none": "none", "target": "red-team", "target-scripted": "scripted"}
    bun_name = {"all": "all rankings", "random": "random 2f+1", "liar": "liar primary"}
    for comp in COMPS:
     for b in BENCH:
        for beh in ("none", "target", "target-scripted"):
            for bundle in ("all", "random", "liar"):
                for r in RULES:
                    for f in (0, 1, 2, 3):
                        k = (comp, b, beh, bundle, r, f)
                        if k not in d:
                            continue
                        ws.append([COMPS[comp], LABEL[b], beh_name[beh], bun_name[bundle], RNAME[r], f or "1-3",
                                   len(d[k]["correct"])] + [value(d, comp, b, beh, bundle, r, f, m)
                                                            for m in ("correct", "liar_win", "decided", "score")])
    for b in BALLOT_BENCH:
        for beh in ("none", "target", "target-scripted"):
            for bundle in ("all", "random", "liar"):
                for r in brules:
                    for f in (0, 1, 2, 3):
                        k = ("mixed", b, beh, bundle, r, f)
                        if k in bal:
                            ws.append(["Mixed", LABEL[b], beh_name[beh], bun_name[bundle], "ballots: " + bnames[r],
                                       f or "1-3", len(bal[k]["correct"])] +
                                      [value(bal, "mixed", b, beh, bundle, r, f, m)
                                       for m in ("correct", "liar_win", "decided", "score")])
    ws.freeze_panes = "A2"
    for i, w in enumerate((16, 14, 10, 14, 20, 6, 11, 9, 10, 10, 8), 1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = w
    ws.auto_filter.ref = ws.dimensions
    wb.save(args.out)
    print(f"wrote {args.out}")
    print("committees per (committee, benchmark, case, rule), f = 1-3:",
          sorted({(COMPS[k[0]], len(v["correct"])) for k, v in d.items() if k[5] == 0}))
    for comp in ("mixed", "ten"):
        print(COMPS[comp])
        for b in BENCH:
            for r in ("median", "noself"):
                print(f"  {LABEL[b]:15} {RNAME[r]:8}", *(f"{value(d, comp, b, beh or 'target', bun, r, 0, 'correct'):6.1f}"
                                                   for beh, bun, _ in CASES))


if __name__ == "__main__":
    main()
