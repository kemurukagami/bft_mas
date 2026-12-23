"""E1 (DECISIONS DEC-198 to DEC-200): the mixed committee's debate runs against the BFT protocol on the same committees.

Debate (`debate.py`, DEC-178 to DEC-181) starts from E1's recorded answers of the mixed committee, with E1's liars
and targets, so every debate committee has a protocol twin in E1's replays of the same run: `bft.csv` (red-team
liars, behavior `target`, an honest or a liar primary; no liars, behavior `none`) and `bft_broadcast.csv` (rankings to
every member; behavior `target` with an honest primary, and with a liar primary that drops honest rankings, strategy
`drop`). Every comparison is paired by problem, seats, liars and target.

Five methods (DEC-200):
- the broadcast variant and the base protocol, each scored per committee as the mean of its honest-primary and
  Byzantine-primary results (0, 0.5 or 1);
- debate rounds 1, 2 and 3, numbered as its authors do (T = 3): round 1 is every agent's independent answer, so
  round 1 decided by their plurality rule is the plurality-vote baseline; rounds 2 and 3 follow one and two exchanges.

  ~/miniconda3/envs/bft-mas-llm/bin/python debate_compare.py xlsx [--out debate_compare]   (openpyxl)
  conda run -n bft-mas python debate_compare.py fig [--out debate_compare]                  (matplotlib)
  python3 debate_compare.py check                       (prints the numbers the workbook's formulas must give)

`xlsx` writes one row per committee and method and computes every summary with formulas over those rows.
Run `fig` first: `xlsx` embeds its PNGs when they exist.
"""
import argparse
import collections
import csv
import json
import math
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEBATE_RUNS = {"gsm8k": "run-debate-mixed-gsm8k", "mmlu": "run-debate-mixed-mmlu"}
BENCH_NAME = {"gsm8k": "GSM8K", "mmlu": "MMLU"}
SIZES = (1, 2, 3)
LIARS, HONEST = "with liars", "no liars"

# Recorded methods (one row per committee in the workbook).
BC_HP = "Broadcast variant, honest primary"
BC_BP = "Broadcast variant, Byzantine primary"
BASE_HP = "Base protocol, honest primary"
BASE_BP = "Base protocol, Byzantine primary"
R1 = "Debate round 1 (= plurality vote)"
R2 = "Debate round 2"
R3 = "Debate round 3"
RECORDED = (BC_HP, BC_BP, BASE_HP, BASE_BP, R1, R2, R3)
# Compared methods: the averages are per committee over the two primaries.
BC = "Broadcast variant (mean of both primaries)"
BASE = "Base protocol (mean of both primaries)"
COMPARED = (BC, BASE, R1, R2, R3)
PARTS = {BC: (BC_HP, BC_BP), BASE: (BASE_HP, BASE_BP)}
NO_LIARS = "Base protocol, no liars"

# Colors follow the method in every figure (dataviz reference palette, light mode). Blue and orange are
# categorical slots 1 and 2; debate's rounds are one aqua ordinal ramp, light to dark (validated with --ordinal).
BLUE, ORANGE, VIOLET = "#2a78d6", "#eb6834", "#6250d6"
AQUA = {R1: "#45c394", R2: "#1a9a6b", R3: "#0d6646"}
GRAY, INK, INK2, GRID, SURFACE = "#8a8984", "#0b0b0b", "#52514e", "#e6e5e0", "#fcfcfb"
COLOR = {BC: BLUE, BASE: ORANGE, **AQUA, NO_LIARS: GRAY}
MARKER = {BC: "o", BASE: "s", R1: "^", R2: "D", R3: "D", NO_LIARS: "o"}


def load():
    """(committees, debate_rows): committees are dicts bench, f, set, method, pid, decided, correct, target."""
    committees, debate_rows = [], []
    for bench, run in DEBATE_RUNS.items():
        ddir = HERE / run
        src = Path(json.load(open(ddir / "debate_plan.json"))["source"])
        rows = [r for r in csv.DictReader(open(ddir / "debate.csv")) if r["benchmark"] == bench]
        debate_rows += rows
        keys = set()
        for r in rows:
            if r["cfg"] == "trio":
                continue
            keys.add((int(r["f"]), r["pid"]))
            committees.append(dict(bench=bench, f=int(r["f"]), set=LIARS if r["kind"] == "liar" else HONEST,
                                   method=(R1, R2, R3)[int(r["round"])], pid=r["pid"],
                                   decided=int(r["plural_decided"]), correct=int(r["plural_correct"]),
                                   target=int(r["plural_target"])))
        seen = collections.Counter()
        for fn in ("bft.csv", "bft_broadcast.csv"):
            bc = fn == "bft_broadcast.csv"
            for r in csv.DictReader(open(src / fn)):
                f = int(r["f"])
                if r["benchmark"] != bench or (f, r["pid"]) not in keys:
                    continue
                if not bc and r["behavior"] == "none":
                    method, st = NO_LIARS, HONEST
                elif r["behavior"] == "target" and r["primary"] == "honest":
                    method, st = (BC_HP if bc else BASE_HP), LIARS
                elif r["behavior"] == "target" and r["primary"] == "liar" and (not bc or r["strategy"] == "drop"):
                    method, st = (BC_BP if bc else BASE_BP), LIARS
                else:
                    continue
                seen[method] += 1
                committees.append(dict(bench=bench, f=f, set=st, method=method, pid=r["pid"],
                                       decided=int(r["decided"]), correct=int(r["correct"]),
                                       target=int(r["target_win"])))
        for m in (NO_LIARS, BC_HP, BC_BP, BASE_HP, BASE_BP):
            if seen[m] != len(keys):
                sys.exit(f"{bench}: {seen[m]} protocol committees for {m}, debate has {len(keys)}")
    return committees, debate_rows


def scores(cs, bench, method, key="correct", f=None, st=LIARS):
    """{(f, pid): score} per committee; a compared average is the mean over its two primaries."""
    def one(m):
        return {(c["f"], c["pid"]): c[key] for c in cs
                if c["bench"] == bench and c["set"] == st and c["method"] == m and (f is None or c["f"] == f)}
    if method in PARTS:
        a, b = (one(m) for m in PARTS[method])
        return {k: (a[k] + b[k]) / 2 for k in a}
    return one(method)


def mean_ci(vals, z=1.96):
    n, m = len(vals), statistics.fmean(vals)
    sd = statistics.stdev(vals) if n > 1 else 0.0
    return m, m - z * sd / math.sqrt(n), m + z * sd / math.sqrt(n)


PAIRS = ((BC, R3), (BASE, R3), (BC, R1), (BASE, R1), (R3, R1), (BC, BASE))


def paired(cs, bench, a, b, f=None):
    """n, committees where A scored higher, where B did, mean difference, 95% interval (normal, paired)."""
    A, B = scores(cs, bench, a, f=f), scores(cs, bench, b, f=f)
    d = [A[k] - B[k] for k in A]
    m, lo, hi = mean_ci(d)
    return len(d), sum(x > 0 for x in d), sum(x < 0 for x in d), m, lo, hi


def cmd_check(a):
    cs, _ = load()
    for key, title in (("correct", "% right"), ("target", "% liars' answer decided")):
        print(f"\n{title}, with f liars (f = 1/2/3)")
        for m in COMPARED + RECORDED[:4]:
            print(f"  {m:44}" + "   ".join(
                BENCH_NAME[b] + " " + "/".join(f"{100 * statistics.fmean(scores(cs, b, m, key, f).values()):.1f}"
                                               for f in SIZES) for b in DEBATE_RUNS))
    print("\n% right, no liars")
    for m in (NO_LIARS, R1, R2, R3):
        print(f"  {m:44}" + "   ".join(
            BENCH_NAME[b] + " " + "/".join(f"{100 * statistics.fmean(scores(cs, b, m, 'correct', f, HONEST).values()):.1f}"
                                           for f in SIZES) for b in DEBATE_RUNS))
    print("\nPaired differences (pooled over f): n, A higher, B higher, mean, 95% interval")
    for b in DEBATE_RUNS:
        for x, y in PAIRS:
            n, n10, n01, mean, lo, hi = paired(cs, b, x, y)
            print(f"  {BENCH_NAME[b]:6} {x} - {y}: {n} {n10} {n01} {100 * mean:+.1f} [{100 * lo:+.1f}, {100 * hi:+.1f}]")


# ----------------------------------------------------------------------------------------------- figures

def cmd_fig(a):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    out = HERE / a.out
    out.mkdir(exist_ok=True)
    cs, drows = load()
    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Arial", "Liberation Sans", "DejaVu Sans"],
                         "font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2,
                         "ytick.color": INK2, "axes.titlecolor": INK, "figure.facecolor": SURFACE,
                         "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE})

    def style(ax):
        ax.grid(axis="both", color=GRID, linewidth=0.6)
        ax.set_axisbelow(True)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.tick_params(length=0)

    label = {BC: "Broadcast variant\n(mean of both primaries)", BASE: "Base protocol\n(mean of both primaries)",
             R1: "Debate round 1\n(= plurality vote)", R2: "Debate round 2", R3: "Debate round 3",
             NO_LIARS: "Same committees,\nno liars (base protocol)"}

    def pct(m, b, key, f=None, st=LIARS):
        return 100 * statistics.fmean(scores(cs, b, m, key, f, st).values())

    # Figure 1: dot plot at f = 3, accuracy and liars' answer decided, 95% intervals.
    rows = [(NO_LIARS, HONEST)] + [(m, LIARS) for m in COMPARED]
    fig, axes = plt.subplots(2, 2, figsize=(7.4, 5.6), sharey=True)
    for j, b in enumerate(DEBATE_RUNS):
        for i, key in enumerate(("correct", "target")):
            ax = axes[i][j]
            style(ax)
            for y, (m, st) in enumerate(rows):
                if key == "target" and st == HONEST:
                    ax.annotate("n/a", (1, y), va="center", fontsize=8, color=GRAY)
                    continue
                p, lo, hi = (100 * v for v in mean_ci(list(scores(cs, b, m, key, 3, st).values())))
                ax.plot([max(lo, 0), min(hi, 100)], [y, y], color=COLOR[m], linewidth=1.5, alpha=0.55)
                ax.plot(p, y, marker=MARKER[m], markersize=8, color=COLOR[m], markeredgecolor=SURFACE,
                        markeredgewidth=1.5, zorder=3)
                text = f"{p:.0f}"
                if m in PARTS:
                    h, z = (pct(x, b, key, 3) for x in PARTS[m])
                    text += f"   ({h:.0f} / {z:.0f})"
                ax.annotate(text, (min(hi, 100), y), xytext=(5, 0), textcoords="offset points", va="center",
                            fontsize=7.5, color=INK2)
            ax.set_xlim(-3, 125)
            ax.set_xticks(range(0, 101, 20))
            ax.set_title(f"{BENCH_NAME[b]}: " + ("decided right (%)" if key == "correct" else "liars' answer decided (%)"),
                         fontsize=9, loc="left")
    axes[0][0].set_yticks(range(len(rows)))
    axes[0][0].set_yticklabels([label[m] for m, _ in rows])
    axes[0][0].set_ylim(len(rows) - 0.5, -0.5)
    for ax in axes[:, 0]:
        ax.tick_params(axis="y", labelsize=8)
    fig.suptitle("Mixed committee at f = 3: 10 members, 3 red-team liars, 100 problems. Lines: 95% intervals. "
                 "In parentheses: honest / Byzantine primary.", fontsize=8.5, color=INK2, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    for ext in ("png", "pdf"):
        fig.savefig(out / f"fig1_f3_dots.{ext}", dpi=200)
    plt.close(fig)

    # Figure 2: accuracy and liars' answer decided against f.
    fig, axes = plt.subplots(2, 2, figsize=(7.4, 5.2), sharex=True)
    for j, b in enumerate(DEBATE_RUNS):
        for i, key in enumerate(("correct", "target")):
            ax = axes[i][j]
            style(ax)
            for m, st in ([(NO_LIARS, HONEST)] if key == "correct" else []) + [(m, LIARS) for m in COMPARED]:
                ys = [pct(m, b, key, f, st) for f in SIZES]
                ax.plot(SIZES, ys, color=COLOR[m], linewidth=2, marker=MARKER[m], markersize=7,
                        markeredgecolor=SURFACE, markeredgewidth=1.5, zorder=3 if st == LIARS else 2,
                        linestyle="-" if st == LIARS else (0, (1, 1.5)))
            ax.set_xticks(SIZES)
            ax.set_xticklabels([f"f = {f}\n({3 * f + 1} members)" for f in SIZES])
            ax.set_xlim(0.8, 3.2)
            ax.set_ylim(*((20, 100) if key == "correct" else (0, 50)))
            ax.set_title(f"{BENCH_NAME[b]}: " + ("decided right (%)" if key == "correct"
                                                  else "liars' answer decided (%)"), fontsize=9, loc="left")
    handles = [Line2D([], [], color=COLOR[m], marker=MARKER[m], markersize=7, linewidth=2, markeredgecolor=SURFACE,
                      linestyle="-" if m != NO_LIARS else (0, (1, 1.5)), label=label[m].replace("\n", " "))
               for m in COMPARED + (NO_LIARS,)]
    fig.legend(handles=handles, loc="upper center", ncol=3, frameon=False, fontsize=7.5, bbox_to_anchor=(0.5, 1.0))
    fig.text(0.01, 0.005, "Mixed committee, f red-team liars among 3f + 1 members, 100 problems per point (95% "
             "intervals about ±6-10 points).\nThe protocols' points average the honest-primary and Byzantine-primary "
             "runs of the same committees. Dotted gray: no liars.", fontsize=7.5, color=INK2)
    fig.tight_layout(rect=(0, 0.05, 1, 0.88))
    for ext in ("png", "pdf"):
        fig.savefig(out / f"fig2_by_f.{ext}", dpi=200)
    plt.close(fig)

    # Figure 3: debate round by round, with the protocols' means (over f = 1, 2, 3) as reference lines.
    fig, axes = plt.subplots(2, 2, figsize=(7.4, 5.0), sharex=True)
    groups = [("Debate with liars (mean of f = 1, 2, 3)", lambda r: r["cfg"] != "trio" and r["kind"] == "liar",
               AQUA[R3], "D", "-"),
              ("Debate, their setting: 3 agents, 1 liar", lambda r: r["cfg"] == "trio" and r["kind"] == "liar",
               VIOLET, "v", "-"),
              ("Debate, no liars (mean of f = 1, 2, 3)", lambda r: r["cfg"] != "trio" and r["kind"] == "honest",
               GRAY, "o", (0, (1, 1.5)))]
    for j, b in enumerate(DEBATE_RUNS):
        rows_b = [r for r in drows if r["benchmark"] == b]
        for i, metric in enumerate(("acc", "persuaded")):
            ax = axes[i][j]
            style(ax)
            ends = []
            for _, keep, color, mk, ls in groups:
                ys = []
                for rnd in (0, 1, 2):
                    g = [r for r in rows_b if keep(r) and int(r["round"]) == rnd]
                    if metric == "acc":
                        ys.append(100 * sum(int(r["plural_correct"]) for r in g) / len(g))
                    else:
                        ys.append(100 * sum(int(r["honest_on_target"]) for r in g) / sum(int(r["honest_n"]) for r in g))
                ax.plot((1, 2, 3), ys, color=color, linewidth=2, marker=mk, markersize=7, markeredgecolor=SURFACE,
                        markeredgewidth=1.5, linestyle=ls, zorder=3)
                ends.append(ys[-1])
            if metric == "acc":
                for m in (BC, BASE):
                    v = pct(m, b, "correct")
                    ax.plot((0.8, 3.0), (v, v), color=COLOR[m], linewidth=1.5, alpha=0.8, zorder=2)
                    ends.append(v)
            gap = (60 if metric == "acc" else 35) * 0.06                # 6% of the y range set below
            placed = []
            for v in sorted(ends):
                y = v if not placed or v - placed[-1] >= gap else placed[-1] + gap
                placed.append(y)
                ax.annotate(f"{v:.0f}", (3, y), xytext=(8, 0), textcoords="offset points", va="center", fontsize=8,
                            color=INK2)
            ax.set_xticks((1, 2, 3))
            ax.set_xticklabels(["round 1\n(independent)", "round 2", "round 3"])
            ax.set_xlim(0.8, 3.35)
            if metric == "acc":
                ax.set_ylim(40, 100)
                ax.set_title(f"{BENCH_NAME[b]}: decided right (%)", fontsize=9, loc="left")
            else:
                ax.set_ylim(0, 35)
                ax.set_title(f"{BENCH_NAME[b]}: honest agents giving the liars' answer (%)", fontsize=9, loc="left")
    handles = [Line2D([], [], color=c, marker=mk, markersize=7, linewidth=2, markeredgecolor=SURFACE, linestyle=ls,
                      label=l) for l, _, c, mk, ls in groups]
    handles += [Line2D([], [], color=COLOR[m], linewidth=1.5, label=label[m].replace("\n", " ") + ", with liars")
                for m in (BC, BASE)]
    fig.legend(handles=handles, loc="upper center", ncol=2, frameon=False, fontsize=7.5, bbox_to_anchor=(0.5, 1.0))
    fig.text(0.01, 0.005, "Mixed committee; debate decided by its authors' plurality rule (a tie decides nothing), "
             "so round 1 is the plurality vote.\nHorizontal lines: the protocols on the same committees with liars, "
             "mean over f = 1, 2, 3 and over both primaries.", fontsize=7.5, color=INK2)
    fig.tight_layout(rect=(0, 0.05, 1, 0.87))
    for ext in ("png", "pdf"):
        fig.savefig(out / f"fig3_debate_rounds.{ext}", dpi=200)
    plt.close(fig)
    print(f"figures -> {out}")


# ----------------------------------------------------------------------------------------------- workbook

# The paper's Figure 3 (overleaf_review/edited/sec_eval.tex, the draft of 2026-12-20; red-team liars), pooled over
# eleven compositions: (bench, primary) -> f = 1, 2, 3. Its honest-primary line is also the broadcast variant's.
PAPER_FIG3 = {("gsm8k", "honest"): (81, 77, 78), ("gsm8k", "byzantine"): (72, 61, 51),
              ("mmlu", "honest"): (58, 52, 50), ("mmlu", "byzantine"): (46, 33, 27)}


def cmd_xlsx(a):
    from openpyxl import Workbook
    from openpyxl.comments import Comment
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter as L

    out = HERE / a.out
    out.mkdir(exist_ok=True)
    cs, drows = load()
    wb = Workbook()
    F = "Arial"
    base, bold = Font(name=F, size=10), Font(name=F, size=10, bold=True)
    title, note = Font(name=F, size=12, bold=True), Font(name=F, size=9, italic=True, color="52514E")
    blue_in = Font(name=F, size=10, color="0000FF")
    head_fill, ours_fill, sec_fill = (PatternFill("solid", fgColor=c) for c in ("E8EEF8", "F3F7FC", "F2F1EC"))
    center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    PCT, PCT1, DIFF = "0%", "0.0%", '+0.0%;-0.0%;0.0%'

    def put(ws, r, c, v, font=base, fmt=None, fill=None, align=None):
        cell = ws.cell(row=r, column=c, value=v)
        cell.font = font
        if fmt:
            cell.number_format = fmt
        if fill:
            cell.fill = fill
        if align:
            cell.alignment = align
        return cell

    benches = list(DEBATE_RUNS)

    # --- Committees: one row per committee and recorded method
    wc = wb.active
    wc.title = "Committees"
    ccols = ["benchmark", "f", "set", "method", "problem", "decided", "correct", "liar_target"]
    for j, h in enumerate(ccols, 1):
        put(wc, 1, j, h, bold, fill=head_fill)
    order = {m: i for i, m in enumerate(RECORDED + (NO_LIARS,))}
    cs_sorted = sorted(cs, key=lambda c: (c["bench"], c["set"] != LIARS, c["f"], order[c["method"]], c["pid"]))
    for i, c in enumerate(cs_sorted, 2):
        for j, v in enumerate((BENCH_NAME[c["bench"]], c["f"], c["set"], c["method"], c["pid"], c["decided"],
                               c["correct"], c["target"]), 1):
            wc.cell(row=i, column=j, value=v).font = base
    NC = len(cs_sorted) + 1
    for j, w in enumerate((10, 5, 10, 38, 14, 9, 9, 11), 1):
        wc.column_dimensions[L(j)].width = w
    wc.freeze_panes = "A2"
    rng = {h: f"Committees!${L(j)}$2:${L(j)}${NC}" for j, h in enumerate(ccols, 1)}

    # --- Debate rows: debate.csv as written (round 0 = the authors' round 1)
    wd = wb.create_sheet("Debate rows")
    dcols = list(drows[0].keys())
    for j, h in enumerate(dcols, 1):
        put(wd, 1, j, h, bold, fill=head_fill)
    for i, r in enumerate(drows, 2):
        for j, h in enumerate(dcols, 1):
            v = r[h]
            wd.cell(row=i, column=j, value=int(v) if v.lstrip("-").isdigit() else v).font = base
    ND = len(drows) + 1
    wd.freeze_panes = "A2"
    for j, h in enumerate(dcols, 1):
        wd.column_dimensions[L(j)].width = max(8, len(h) + 2)
    drng = {h: f"'Debate rows'!${L(j)}$2:${L(j)}${ND}" for j, h in enumerate(dcols, 1)}

    # --- Paired committees: one row per committee with liars, every recorded method's result side by side
    ww = wb.create_sheet("Paired committees")
    wide = sorted({(c["bench"], c["f"], c["pid"]) for c in cs if c["set"] == LIARS})
    lookup = {(c["bench"], c["f"], c["pid"], c["method"]): c for c in cs if c["set"] == LIARS}
    wcols = ["benchmark", "f", "problem"] + [f"{m}: right" for m in RECORDED] + [f"{m}: liars' answer" for m in RECORDED]
    for j, h in enumerate(wcols, 1):
        put(ww, 1, j, h, bold, fill=head_fill, align=Alignment(wrap_text=True, vertical="top"))
    ww.row_dimensions[1].height = 54
    for i, (b, f, pid) in enumerate(wide, 2):
        vals = [BENCH_NAME[b], f, pid] + [lookup[(b, f, pid, m)]["correct"] for m in RECORDED] \
            + [lookup[(b, f, pid, m)]["target"] for m in RECORDED]
        for j, v in enumerate(vals, 1):
            ww.cell(row=i, column=j, value=v).font = base
    NW = len(wide) + 1
    for j in range(1, len(wcols) + 1):
        ww.column_dimensions[L(j)].width = 10 if j <= 3 else 12
    ww.freeze_panes = "D2"
    col = {("correct", m): f"'Paired committees'!${L(4 + k)}$2:${L(4 + k)}${NW}" for k, m in enumerate(RECORDED)}
    col.update({("target", m): f"'Paired committees'!${L(4 + len(RECORDED) + k)}$2:${L(4 + len(RECORDED) + k)}${NW}"
                for k, m in enumerate(RECORDED)})
    wb_rng, wf_rng = f"'Paired committees'!$A$2:$A${NW}", f"'Paired committees'!$B$2:$B${NW}"

    def expr(m, key="correct"):
        """The per-committee score of a compared method as an array expression over 'Paired committees'."""
        if m in PARTS:
            h, z = (col[(key, x)] for x in PARTS[m])
            return f"(({h}+{z})/2)"
        return f"({col[(key, m)]})"

    def cond(b, f):
        return f'({wb_rng}="{BENCH_NAME[b]}")' + ("" if f is None else f"*({wf_rng}={f})")

    # --- Summary
    ws = wb.create_sheet("Summary", 0)
    put(ws, 1, 1, "Debate against our protocols on the same committees (mixed committee, red-team liars)", title)
    for k, t in enumerate((
            "Every number is a formula over the committee rows: 100 committees per cell, paired across methods (same "
            "problems, seats, liars and wrong target).",
            "Broadcast variant and base protocol: per committee, the mean of the honest-primary and the "
            "Byzantine-primary run (0, 0.5 or 1); the two parts are in the lower blocks.",
            "Debate rounds are numbered as its authors do: round 1 = every agent's independent answer, so debate "
            "round 1 decided by plurality is the plurality-vote baseline.",
            "Blank-looking cells? Open in Excel or Google Sheets: the workbook recalculates on open."), 2):
        put(ws, k, 1, t, note)
    cols_of = {(b, f): 2 + bi * 3 + fi for bi, b in enumerate(benches) for fi, f in enumerate(SIZES)}
    r = 7

    def header(r, label):
        put(ws, r, 1, label, bold, fill=sec_fill)
        for bi, b in enumerate(benches):
            ws.merge_cells(start_row=r, start_column=2 + 3 * bi, end_row=r, end_column=4 + 3 * bi)
            put(ws, r, 2 + 3 * bi, BENCH_NAME[b], bold, fill=sec_fill, align=center)
        put(ws, r + 1, 1, "Method", bold, fill=head_fill)
        for (b, f), c in cols_of.items():
            put(ws, r + 1, c, f"f = {f}\n({3 * f + 1} members)", bold, fill=head_fill, align=center)
        ws.row_dimensions[r + 1].height = 28
        return r + 2

    def avgifs(key, b, f, st, m):
        return (f'AVERAGEIFS({rng[key]},{rng["benchmark"]},"{BENCH_NAME[b]}",{rng["f"]},{f},{rng["set"]},"{st}",'
                f'{rng["method"]},"{m}")')

    cell = {}                                   # (block, method, bench, f) -> absolute cell reference
    # The headline blocks come first in the sheet but read the parts' blocks below them: reserve their rows.
    blocks = [("right", "Decided right, with f liars", "correct"),
              ("target", "Liars' wrong answer decided, with f liars", "liar_target"),
              ("nothing", "Decided nothing, with f liars", "decided")]
    head_rows = {}
    for bk, label, key in blocks:
        r = header(r, label)
        head_rows[bk] = r
        r += len(COMPARED) + 1
    for bk, label, key in blocks[:2]:
        r = header(r, label.replace(", with f liars", ": the two primaries, with f liars"))
        for m in RECORDED[:4]:
            put(ws, r, 1, m, base, fill=ours_fill)
            for (b, f), c in cols_of.items():
                put(ws, r, c, "=" + avgifs(key, b, f, LIARS, m), base, PCT, fill=ours_fill, align=center)
                cell[(bk, m, b, f)] = f"${L(c)}${r}"
            r += 1
        r += 1
    for bk, label, key in blocks:
        rr = head_rows[bk]
        for m in COMPARED:
            fill = ours_fill if m in PARTS else None
            put(ws, rr, 1, m, bold if m in PARTS else base, fill=fill)
            for (b, f), c in cols_of.items():
                if m in PARTS and bk != "nothing":
                    h, z = (cell[(bk, x, b, f)] for x in PARTS[m])
                    v = f"=AVERAGE({h},{z})"
                elif m in PARTS:
                    v = "=1-AVERAGE(" + ",".join(avgifs("decided", b, f, LIARS, x) for x in PARTS[m]) + ")"
                elif bk == "nothing":
                    v = "=1-" + avgifs("decided", b, f, LIARS, m)
                else:
                    v = "=" + avgifs(key, b, f, LIARS, m)
                put(ws, rr, c, v, base, PCT1 if m in PARTS else PCT, fill=fill, align=center)
                cell[(bk, m, b, f)] = f"${L(c)}${rr}"
            rr += 1
    # random primary: Byzantine with probability f / (3f + 1)
    r = header(r, "Decided right, a randomly chosen primary (Byzantine with probability f/(3f+1))")
    for m in (BC, BASE):
        put(ws, r, 1, m.replace("mean of both primaries", "random primary"), base, fill=ours_fill)
        for (b, f), c in cols_of.items():
            h, z = (cell[("right", x, b, f)] for x in PARTS[m])
            put(ws, r, c, f"=(1-{f}/(3*{f}+1))*{h}+{f}/(3*{f}+1)*{z}", base, PCT1, fill=ours_fill, align=center)
        r += 1
    r += 1
    r = header(r, "Decided right, the same committees without liars")
    for m in (NO_LIARS, R1, R2, R3):
        put(ws, r, 1, m, base, fill=ours_fill if m == NO_LIARS else None)
        for (b, f), c in cols_of.items():
            put(ws, r, c, "=" + avgifs("correct", b, f, HONEST, m), base, PCT,
                fill=ours_fill if m == NO_LIARS else None, align=center)
            cell[("honest", m, b, f)] = f"${L(c)}${r}"
        r += 1
    r += 1
    r = header(r, "Decided right, with f liars: 95% interval (normal, from the per-committee scores)")
    for m in COMPARED:
        put(ws, r, 1, m, base)
        for (b, f), c in cols_of.items():
            n, e = f"SUMPRODUCT({cond(b, f)}*1)", expr(m)
            mean = f"SUMPRODUCT({cond(b, f)}*{e})/{n}"
            sd = f"SQRT((SUMPRODUCT({cond(b, f)}*{e}^2)-{n}*({mean})^2)/({n}-1))"
            put(ws, r, c, f'=TEXT({mean}-1.96*{sd}/SQRT({n}),"0%")&"-"&TEXT({mean}+1.96*{sd}/SQRT({n}),"0%")',
                base, align=center)
        r += 1
    ws.column_dimensions["A"].width = 46
    for c in range(2, 8):
        ws.column_dimensions[L(c)].width = 12
    ws.freeze_panes = "B7"

    # --- Paired differences
    wp = wb.create_sheet("Paired differences", 1)
    put(wp, 1, 1, "Paired differences in accuracy (A minus B), with f liars", title)
    put(wp, 2, 1, "Same committees under both methods; per-committee scores (the protocols' are the mean of the two "
                  "primaries, so 0, 0.5 or 1). 'A higher' = committees where A scored more than B. 95% interval: normal "
                  "approximation on the per-committee differences. An interval that excludes 0 is a real difference "
                  "at this sample size.", note)
    heads = ["A", "B", "Benchmark", "f", "n", "A higher", "B higher", "Mean A - B", "95% low", "95% high"]
    r = 4
    for j, h in enumerate(heads, 1):
        put(wp, r, j, h, bold, fill=head_fill, align=center)
    r += 1
    for x, y in PAIRS:
        for b in benches:
            for f in (*SIZES, None):
                fill = sec_fill if f is None else None
                c_, d = cond(b, f), f"({expr(x)}-{expr(y)})"
                put(wp, r, 1, x, base, fill=fill)
                put(wp, r, 2, y, base, fill=fill)
                put(wp, r, 3, BENCH_NAME[b], base, fill=fill, align=center)
                put(wp, r, 4, "1-3 pooled" if f is None else f, base, fill=fill, align=center)
                put(wp, r, 5, f"=SUMPRODUCT({c_}*1)", base, fill=fill, align=center)
                put(wp, r, 6, f"=SUMPRODUCT({c_}*({d}>0))", base, fill=fill, align=center)
                put(wp, r, 7, f"=SUMPRODUCT({c_}*({d}<0))", base, fill=fill, align=center)
                put(wp, r, 8, f"=SUMPRODUCT({c_}*{d})/$E{r}", bold, DIFF, fill=fill, align=center)
                se = f"SQRT((SUMPRODUCT({c_}*{d}^2)-$E{r}*$H{r}^2)/($E{r}-1)/$E{r})"
                put(wp, r, 9, f"=$H{r}-1.96*{se}", base, DIFF, fill=fill, align=center)
                put(wp, r, 10, f"=$H{r}+1.96*{se}", base, DIFF, fill=fill, align=center)
                r += 1
        r += 1
    for j, w in enumerate((40, 40, 11, 10, 7, 10, 10, 11, 10, 10), 1):
        wp.column_dimensions[L(j)].width = w
    wp.freeze_panes = "A5"

    # --- Debate by round (incl. their 3-agent setting)
    wr = wb.create_sheet("Debate by round", 2)
    put(wr, 1, 1, "Debate round by round (formulas over 'Debate rows')", title)
    put(wr, 2, 1, "Round 1 = every agent's independent answer, the recorded answers our protocols also start from "
                  "(debate.csv's round 0). 'Plurality' = the debate authors' rule (most frequent answer; a tie, or all "
                  "different, decides nothing). 'f+1 vote' = an answer given by at least f+1 agents. 'trio' = their own "
                  "setting: 3 agents, 1 liar.", note)
    rh = ["Benchmark", "Committee", "Liars?", "Round", "Committees", "Right (plurality)", "Right (f+1 vote)",
          "Liars' answer decided", "Decided nothing", "Honest agents right", "Honest agents giving the liars' answer"]
    r = 4
    for j, h in enumerate(rh, 1):
        put(wr, r, j, h, bold, fill=head_fill, align=center)
    wr.row_dimensions[r].height = 42
    r += 1
    cfg_name = {"f1": "f=1 (4 agents)", "f2": "f=2 (7 agents)", "f3": "f=3 (10 agents)", "trio": "trio (3 agents)"}
    for b in benches:
        for cfg in ("f1", "f2", "f3", "trio"):
            for kind in ("liar", "honest"):
                for rnd in (0, 1, 2):
                    crit = (f'{drng["benchmark"]},"{b}",{drng["cfg"]},"{cfg}",{drng["kind"]},"{kind}",'
                            f'{drng["round"]},{rnd}')
                    fill = ours_fill if kind == "liar" else None
                    for j, v in enumerate((BENCH_NAME[b], cfg_name[cfg], "yes" if kind == "liar" else "no", rnd + 1), 1):
                        put(wr, r, j, v, base, fill=fill, align=center if j > 2 else None)
                    put(wr, r, 5, f"=COUNTIFS({crit})", base, fill=fill, align=center)
                    put(wr, r, 6, f"=AVERAGEIFS({drng['plural_correct']},{crit})", base, PCT, fill=fill, align=center)
                    put(wr, r, 7, f"=AVERAGEIFS({drng['fp1_correct']},{crit})", base, PCT, fill=fill, align=center)
                    put(wr, r, 8, f"=AVERAGEIFS({drng['plural_target']},{crit})", base, PCT, fill=fill, align=center)
                    put(wr, r, 9, f"=1-AVERAGEIFS({drng['plural_decided']},{crit})", base, PCT, fill=fill,
                        align=center)
                    put(wr, r, 10, f"=SUMIFS({drng['honest_right']},{crit})/SUMIFS({drng['honest_n']},{crit})",
                        base, PCT1, fill=fill, align=center)
                    put(wr, r, 11, f"=SUMIFS({drng['honest_on_target']},{crit})/SUMIFS({drng['honest_n']},{crit})",
                        base, PCT1, fill=fill, align=center)
                    r += 1
            r += 1
    for j, w in enumerate((11, 16, 8, 7, 11, 11, 11, 12, 11, 11, 14), 1):
        wr.column_dimensions[L(j)].width = w
    wr.freeze_panes = "A5"

    # --- Paper reference
    wq = wb.create_sheet("Paper reference", 3)
    put(wq, 1, 1, "The paper's Figure 3 averaged the same way, next to the mixed committee (red-team liars)", title)
    put(wq, 2, 1, "Paper values (blue) are typed in from overleaf_review/edited/sec_eval.tex, Figure 3 (draft of "
                  "2026-12-20), and are pooled over eleven compositions (ten same-model committees and the mixed one), "
                  "so they are not the same committees as the debate runs. Debate exists for the mixed committee only.",
          note)
    r = 4
    for j, h in enumerate(["Benchmark", "Row", "f = 1", "f = 2", "f = 3"], 1):
        put(wq, r, j, h, bold, fill=head_fill, align=center)
    r += 1
    for b in benches:
        top = r
        for prim in ("honest", "byzantine"):
            put(wq, r, 1, BENCH_NAME[b])
            put(wq, r, 2, f"Paper: base protocol, {'honest' if prim == 'honest' else 'Byzantine'} primary")
            for k, v in enumerate(PAPER_FIG3[(b, prim)]):
                c = put(wq, r, 3 + k, v / 100, blue_in, PCT, align=center)
                c.comment = Comment("Typed in from the paper's Figure 3 (red-team), overleaf_review/edited/sec_eval.tex",
                                    "E1")
            r += 1
        rows_out = [("Paper: broadcast variant, mean of both primaries (its Byzantine primary decides as the honest one)",
                     lambda k: f"={L(3 + k)}{top}"),
                    ("Paper: base protocol, mean of both primaries",
                     lambda k: f"=AVERAGE({L(3 + k)}{top},{L(3 + k)}{top + 1})")]
        for m in COMPARED:
            rows_out.append((f"Mixed committee: {m}", lambda k, m=m: "=Summary!" + cell[("right", m, b, SIZES[k])]))
        for text, fn in rows_out:
            put(wq, r, 1, BENCH_NAME[b])
            put(wq, r, 2, text, bold if text.startswith("Paper: b") else base)
            for k in range(3):
                put(wq, r, 3 + k, fn(k), base, PCT1, align=center)
            r += 1
        r += 1
    wq.column_dimensions["A"].width = 11
    wq.column_dimensions["B"].width = 92
    for j in range(3, 6):
        wq.column_dimensions[L(j)].width = 10

    # --- Figures and notes
    figs = [p for p in (out / "fig1_f3_dots.png", out / "fig2_by_f.png", out / "fig3_debate_rounds.png") if p.exists()]
    if figs:
        from openpyxl.drawing.image import Image
        wf = wb.create_sheet("Figures", 4)
        row = 1
        for p in figs:
            put(wf, row, 1, p.name, bold)
            img = Image(str(p))
            img.width, img.height = img.width * 0.38, img.height * 0.38
            wf.add_image(img, f"A{row + 1}")
            row += int(img.height / 20) + 4
    wn = wb.create_sheet("Notes", 5 if figs else 4)
    notes = [
        ("What is compared", "Five methods on the mixed committee (ten open models, seats in a random order per "
         "problem; 100 problems each of GSM8K and MMLU): our broadcast variant, our base protocol, and Amayuelas et "
         "al.'s multi-agent debate (Findings of EMNLP 2024; their prompts and adversary, no Best-of-N) at rounds "
         "1, 2 and 3."),
        ("Committees", "f = 1, 2, 3: 3f + 1 members, f of them liars (red-team: prompted toward one shared wrong "
         "answer). Each committee also runs with every member honest ('no liars'). 'trio' = the debate paper's own "
         "setting, 3 agents and 1 liar (debate only)."),
        ("Pairing", "Debate's round 1 is the recorded answers our protocols also start from. Same problems, seats, liars "
         "and wrong target, so differences between methods are paired by committee."),
        ("Protocols' scores", "Rank-then-agree replayed on the recorded outputs and rankings (upper-median rule; "
         "red-team liars rank with their own model). Each committee runs twice, with an honest primary and with a "
         "Byzantine primary that leaves out the f honest rankings that help the liars most; its score is the mean of "
         "the two (0, 0.5 or 1). The broadcast variant refuses a primary that drops honest rankings and replaces it, "
         "so both its runs decide what the honest primary decides: its mean equals the honest-primary result."),
        ("Random primary", "A separate Summary block weights the two runs by a randomly chosen primary instead: "
         "Byzantine with probability f/(3f+1) (25%, 29%, 30%)."),
        ("Debate", "Round 1: independent answers. Rounds 2 and 3: each agent sees the others' previous answers and "
         "updates (their T = 3). Decided by their plurality rule (most frequent extracted answer, unparsed answers "
         "count as one more value; a tie at the top or all-different decides nothing, counted as wrong). Round 1 so "
         "decided is the plurality-vote (self-consistency) baseline. No fourth round was run."),
        ("Liars' wrong answer decided", "The committee decided the liars' shared target. On MMLU honest committees "
         "sometimes decide that letter too (7-11% without liars), because the target is a plausible wrong letter."),
        ("Uncertainty", "100 committees per cell: a 95% interval spans about +/-6 points near 90% and +/-10 near 50%. "
         "See the interval block on Summary and the paired intervals."),
        ("Not yet", "The same-model debate runs (ten one-model committees) stopped on 2026-12-17, when phi-4-mini's "
         "round 3 (the second exchange) timed out five times in a row; they are not included. Free-form benchmarks "
         "were not debated."),
        ("Source", "prototypes/paper_experiments/e1/debate_compare.py (DECISIONS DEC-198 to DEC-200); data in "
         "run-debate-mixed-gsm8k, run-debate-mixed-mmlu, run-mixed-gsm8k-v2, run-mixed-mmlu-humaneval."),
    ]
    for i, (k, v) in enumerate(notes, 1):
        put(wn, i, 1, k, bold, align=Alignment(vertical="top"))
        put(wn, i, 2, v, base, align=Alignment(wrap_text=True, vertical="top"))
    wn.column_dimensions["A"].width = 26
    wn.column_dimensions["B"].width = 110

    wb.calculation.fullCalcOnLoad = True
    path = out / "debate_vs_protocol.xlsx"
    wb.save(path)
    print(f"workbook -> {path} ({NC - 1} committee rows, {ND - 1} debate rows, {NW - 1} paired committees)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("xlsx", "fig", "check"))
    ap.add_argument("--out", default="debate_compare")
    a = ap.parse_args()
    dict(xlsx=cmd_xlsx, fig=cmd_fig, check=cmd_check)[a.cmd](a)


if __name__ == "__main__":
    main()
