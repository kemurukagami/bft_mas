"""Figures for E2 and E3 (DECISIONS DEC-88, DEC-94, DEC-95) from the CSV files the experiment scripts write.

Usage: python plot.py RESULTS_DIR FIGURES_DIR [e2] [e3] [x23] [x24]
(DEC-140: RESULTS_DIR results/avg_shares holds X28's and X29's rows with the 40% and 60% batches, drawn as more task
shares; the E3 share lines use one hue, light to dark.)
Writes fig_e2_plans (E2, X26), fig_e3_scaling and fig_e3_baselines (E3, X25), and the first versions'
fig_e2_cost (X23) and fig_e3_time (X24), each as .pdf for the paper and .png to look at.
Colors are the first slots of the dataviz reference palette, in fixed order: blue, orange, aqua,
yellow (the first three validated for every pair, the first four for adjacent pairs). fig_e2_plans
shows four series together, so it uses the first three and draws the fourth (the greedy plan) in
neutral ink with hollow markers and dashed lines: orange and yellow fail the all-pairs check.
"""
import csv
import glob
import os
import statistics as st
import sys
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                                          # noqa: E402
from matplotlib.lines import Line2D                                      # noqa: E402

BLUE, ORANGE, AQUA, YELLOW = "#2a78d6", "#eb6834", "#1baf7a", "#eda100"
INK, INK2, MUTED, GRID, AXIS = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"

plt.rcParams.update({
    "font.family": "sans-serif", "font.size": 7.5, "axes.titlesize": 8, "axes.labelsize": 7.5,
    "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7,
    "axes.edgecolor": AXIS, "axes.linewidth": 0.6, "axes.labelcolor": INK2, "axes.titlecolor": INK,
    "xtick.color": MUTED, "ytick.color": MUTED, "xtick.labelcolor": INK2, "ytick.labelcolor": INK2,
    "xtick.major.width": 0.6, "ytick.major.width": 0.6, "xtick.major.size": 2.5, "ytick.major.size": 2.5,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.5, "axes.axisbelow": True,
    "axes.spines.top": False, "axes.spines.right": False,
    "lines.linewidth": 1.5, "lines.solid_capstyle": "round", "lines.solid_joinstyle": "round",
    "legend.frameon": False, "pdf.fonttype": 42, "savefig.dpi": 300,
})


def save(fig, out, name):
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(out, f"{name}.{ext}"), bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


# -- E2 ------------------------------------------------------------------------------------------

# Three hues, validated for every pair; the greedy plan (the planner without its solver) is a neutral
# series with hollow markers and dashed lines, since no fourth hue passes against all three.
E2_COLOR = {"planner": BLUE, "compute-only": ORANGE, "co-located": AQUA, "greedy": INK}
E2_DASH = {"greedy": (0, (3, 1.5))}
E2_NAME = {"planner": "planner", "compute-only": "compute-only", "co-located": "co-located",
           "greedy": "planner's greedy plan"}


def figure_e2(results, out):
    rows = load(results, "e2_plans.csv")
    for r in rows:
        for k in ("agents", "tasks", "seed", "message_factor", "served"):
            r[k] = int(r[k])
        for k in ("seconds", "planned_cost", "message_cost"):
            r[k] = float(r[k])
    cells = sorted({(r["agents"], r["tasks"]) for r in rows})
    factors = sorted({r["message_factor"] for r in rows})
    pools = sorted({a for a, _ in cells})
    groups = [[i for i, c in enumerate(cells) if c[0] == a] for a in pools]
    xs = {c: i for i, c in enumerate(cells)}
    fig, grid = plt.subplots(3, 2, figsize=(7.0, 6.6), gridspec_kw={"wspace": 0.22, "hspace": 0.72})
    (a, b), (c, d), (e, g) = grid
    from matplotlib.transforms import blended_transform_factory

    def cell_axis(ax):
        """Tasks under each tick, the agent pool under each group, a divider between pools."""
        ax.set_xticks(range(len(cells)))
        ax.set_xticklabels([str(t) for _, t in cells], fontsize=5.6)
        ax.set_xlim(-0.6, len(cells) - 0.4)
        ax.grid(axis="x", visible=False)
        under = blended_transform_factory(ax.transData, ax.transAxes)
        for a, idx in zip(pools, groups):
            ax.text(st.mean(idx), -0.16, f"{a:,}", transform=under, ha="center", va="top", fontsize=6.4,
                    color=INK, fontweight="bold")
            if idx[0] > 0:
                ax.axvline(idx[0] - 0.5, color=GRID, linewidth=0.8, zorder=1)
        ax.set_xlabel("tasks (upper row) in a pool of agents (lower row, bold)", labelpad=13)

    def by_group(ax, values, **style):
        """One line per agent pool, so that lines never join different pools."""
        for n, idx in enumerate(groups):
            ax.plot(idx, [values[i] for i in idx], **style, label=style.get("label") if n == 0 else None)

    def ratio(r):
        return r["planned_cost"] / float(r["planner_same_tasks"])

    # (a)-(c) cost against the planner's for the same tasks, at each message factor
    offsets = {"greedy": -0.22, "compute-only": 0.0, "co-located": 0.22}
    for ax, f, label in zip((a, b, c), factors, "abc"):
        for m, dx in offsets.items():
            pts = [r for r in rows if r["method"] == m and r["message_factor"] == f and r["planner_same_tasks"] != ""]
            ax.scatter([xs[r["agents"], r["tasks"]] + dx for r in pts], [ratio(r) for r in pts],
                       s=5, color=E2_COLOR[m], alpha=0.45, linewidth=0, zorder=2)
            hollow = m in E2_DASH
            ax.scatter([i + dx for i in range(len(cells))],
                       [st.median(ratio(r) for r in pts if (r["agents"], r["tasks"]) == c) for c in cells],
                       s=14, facecolor="white" if hollow else E2_COLOR[m], edgecolor=E2_COLOR[m] if hollow else "white",
                       linewidth=0.8 if hollow else 0.6, zorder=3)
        ax.axhline(1, color=INK2, linewidth=0.8, zorder=1)
        ax.set_title(f"({label}) Cost, messages × {f}", loc="left", pad=4)
        ax.set_ylabel("cost ÷ planner's (same tasks)")
        cell_axis(ax)

    # (d) tasks served, at message prices x 1
    for m, dx in (("planner", -0.33), *offsets.items()):
        pts = [r for r in rows if r["method"] == m and r["message_factor"] == factors[0]]
        d.scatter([xs[r["agents"], r["tasks"]] + dx for r in pts], [100 * r["served"] / r["tasks"] for r in pts],
                  s=6, color=E2_COLOR[m], alpha=0.5, linewidth=0, zorder=2)
        by_group(d, [st.mean(100 * r["served"] / r["tasks"] for r in pts if (r["agents"], r["tasks"]) == c) for c in cells],
                 color=E2_COLOR[m], linewidth=1.1, zorder=3, linestyle=E2_DASH.get(m, "-"))
    d.text(len(cells) - 0.5, 100.6, "planner and greedy plan: all, always", color=INK2, fontsize=5.6, ha="right", va="bottom")
    served = [100 * r["served"] / r["tasks"] for r in rows if r["message_factor"] == factors[0]]
    d.set_ylim(min(84, 5 * int(min(served) / 5) - 1), 102.5)
    d.set_ylabel("tasks served (%)")
    d.set_title(f"(d) Tasks served, messages × {factors[0]}", loc="left", pad=4)
    cell_axis(d)

    # (e) time from the parsed batch to the plan, all factors
    for m in ("planner", "greedy", "co-located", "compute-only"):
        pts = [r for r in rows if r["method"] == m]
        lo = [min(r["seconds"] for r in pts if (r["agents"], r["tasks"]) == c) for c in cells]
        hi = [max(r["seconds"] for r in pts if (r["agents"], r["tasks"]) == c) for c in cells]
        e.vlines(range(len(cells)), lo, hi, color=E2_COLOR[m], linewidth=1.0, alpha=0.5, zorder=2)
        by_group(e, [st.median(r["seconds"] for r in pts if (r["agents"], r["tasks"]) == c) for c in cells],
                 color=E2_COLOR[m], linewidth=1.1, marker="o", markersize=3.0 if m in E2_DASH else 2.8, zorder=3,
                 linestyle=E2_DASH.get(m, "-"), markerfacecolor="white" if m in E2_DASH else E2_COLOR[m])
    e.set_yscale("log")
    log_ticks(e, "y", [0.01, 0.1, 1, 10])
    e.set_ylabel("time to plan (s)")
    e.set_title("(e) Time, parsed batch to plan", loc="left", pad=4)
    cell_axis(e)

    # (f) messages' share of the plan's cost, by message factor
    for m in ("compute-only", "planner", "co-located"):
        pts = [r for r in rows if r["method"] == m and r["planned_cost"]]
        share = {f: [100 * r["message_cost"] / r["planned_cost"] for r in pts if r["message_factor"] == f] for f in factors}
        g.fill_between(factors, [min(share[f]) for f in factors], [max(share[f]) for f in factors],
                       color=E2_COLOR[m], alpha=0.12, linewidth=0)
        g.plot(factors, [st.median(share[f]) for f in factors], color=E2_COLOR[m], linewidth=1.3, marker="o",
               markersize=3.2)
    g.set_xscale("log")
    log_ticks(g, "x", factors)
    g.set_ylim(0, 100)
    g.set_xlabel("message prices × factor")
    g.set_ylabel("messages' share of cost (%)")
    g.set_title("(f) Messages in the cost", loc="left", pad=4)

    fig.legend(handles=[Line2D([], [], color=E2_COLOR[m], marker="o", markersize=3.5, linewidth=1.3, label=E2_NAME[m],
                               linestyle=E2_DASH.get(m, "-"), markerfacecolor="white" if m in E2_DASH else E2_COLOR[m])
                        for m in ("planner", "greedy", "compute-only", "co-located")],
               loc="upper center", ncol=4, bbox_to_anchor=(0.5, 0.995), fontsize=6.8, handlelength=1.8)
    save(fig, out, "fig_e2_plans")


# -- The first E2 (X23) ---------------------------------------------------------------------------

def figure_x23(results, out):
    rows = [r for p in sorted(glob.glob(os.path.join(results, "e2_f*_h*.csv"))) for r in csv.DictReader(open(p))]
    ratios = sorted({float(r["ratio"]) for r in rows})
    by = defaultdict(list)                       # (method, f, ratio) -> per-batch values
    for r in rows:
        key = (r["method"], int(r["f"]), float(r["ratio"]))
        if r["method"] == "planner":
            by[key].append(100 * float(r["share_multi_region"]))
        else:
            by[key].append(int(r["planned_cost"]) / int(r["ours_planned_same_tasks"]))
    unserved = defaultdict(list)
    for r in rows:
        if r["method"] == "compute-only":
            unserved[int(r["f"])].append(int(r["unserved"]) / int(r["tasks"]))

    fig, axes = plt.subplots(1, 3, figsize=(7.0, 2.05), gridspec_kw={"wspace": 0.42})
    colors = {1: BLUE, 2: ORANGE}
    panels = [("compute-only", "(a) Cheapest compute, anywhere", "cost ÷ planner's cost"),
              ("co-located", "(b) Cheapest compute, one region", "cost ÷ planner's cost"),
              ("planner", "(c) Planner's committees over >1 region", "share of committees (%)")]
    for ax, (method, title, ylabel) in zip(axes, panels):
        for f in (1, 2):
            mean = [st.mean(by[method, f, x]) for x in ratios]
            lo = [min(by[method, f, x]) for x in ratios]
            hi = [max(by[method, f, x]) for x in ratios]
            ax.fill_between(ratios, lo, hi, color=colors[f], alpha=0.12, linewidth=0)
            ax.plot(ratios, mean, color=colors[f], marker="o", markersize=3.6, markeredgecolor="white",
                    markeredgewidth=0.8, label=f"f = {f}")
        ax.set_xscale("log", base=2)
        ax.set_xticks(ratios)
        ax.set_xticklabels(["1/16", "1/4", "1", "4", "16"])
        ax.minorticks_off()
        ax.set_title(title, loc="left", pad=4)
        ax.set_ylabel(ylabel)
        ax.set_xlabel("message price ÷ compute price")
    a, b, c = axes
    a.axhline(1, color=INK2, linewidth=0.8, zorder=1)
    a.set_ylim(0.9, 4.4)
    a.text(16, 1.06, "planner = 1", color=INK2, fontsize=6.5, va="bottom", ha="right")
    every = [v for vs in unserved.values() for v in vs]
    a.text(1 / 16, 4.3, f"and misses {st.mean(every):.0%} of deadlines", color=INK2, fontsize=6.5, va="top")
    b.axhline(1, color=INK2, linewidth=0.8, zorder=1)
    b.set_ylim(0.955, 1.045)
    b.text(16, 1.002, "planner = 1", color=INK2, fontsize=6.5, va="bottom", ha="right")
    b.text(16, 0.958, "below 1: rule cheaper", color=MUTED, fontsize=6.5, va="bottom", ha="right")
    c.set_ylim(-3, 100)
    c.legend(loc="upper right", handlelength=1.6)
    save(fig, out, "fig_e2_cost")


# -- The first E3 (X24) ---------------------------------------------------------------------------

def figure_x24(results, out):
    # e3.csv holds the first 24 runs, written before the solver_status and tie_break columns were
    # added; e3_part2.csv the rest. A first-file run planned with the solver at its 30 s limit can only
    # have stopped in the tie-break (an unproven plan is not accepted), so it is marked as such.
    rows = []
    for name in ("e3.csv", "e3_part2.csv"):
        for r in csv.DictReader(open(os.path.join(results, name))):
            if not r.get("tie_break"):
                r["tie_break"] = "INCOMPLETE" if r["status"] == "PLANNED" and float(r["solve_s"]) >= 29.9 else "LEXICOGRAPHIC"
            rows.append(r)
    sizes = sorted({int(r["agents"]) for r in rows})
    groups = defaultdict(list)
    for r in rows:
        groups[int(r["f"]), int(r["tight"])].append(r)

    fig, (a, b) = plt.subplots(1, 2, figsize=(7.0, 2.25), gridspec_kw={"wspace": 0.3, "width_ratios": [1.15, 1]})
    colors = {1: BLUE, 2: ORANGE}
    offsets = {(1, 0): 0.93, (1, 1): 0.975, (2, 0): 1.025, (2, 1): 1.07}     # spread the dots of one size
    fixed = [st.median(float(r["parse_s"]) + float(r["generate_s"]) + float(r["validate_s"])
                       for r in rows if int(r["agents"]) == s) for s in sizes]
    total = [st.median(float(r["total_s"]) for r in rows if int(r["agents"]) == s) for s in sizes]
    a.plot(sizes, fixed, color=INK2, zorder=3)
    a.plot(sizes, total, color=MUTED, linestyle="--", linewidth=1.2, zorder=3)
    for r in rows:
        key = (int(r["f"]), int(r["tight"]))
        color = colors[key[0]]
        x, y = int(r["agents"]) * offsets[key], float(r["total_s"])
        if r["status"] != "PLANNED":
            a.scatter(x, y, s=26, marker="X", color=color, edgecolor=INK, linewidth=0.5, zorder=4)
        elif r["tie_break"] == "INCOMPLETE":
            a.scatter(x, y, s=18, marker="o", facecolor="white", edgecolor=color, linewidth=1.1, zorder=4)
        else:
            a.scatter(x, y, s=13, marker="o", color=color, edgecolor="white", linewidth=0.6, zorder=4)
    a.set_xscale("log")
    a.set_yscale("log")
    a.set_xticks(sizes)
    a.set_xticklabels([f"{s:,}" for s in sizes])
    a.minorticks_off()
    a.set_yticks([2, 5, 10, 20, 50])
    a.set_yticklabels(["2", "5", "10", "20", "50"])
    a.set_ylim(2.5, 60)
    a.set_xlabel("agents (100 tasks, 12 regions)")
    a.set_ylabel("planning time (s)")
    a.set_title("(a) Time to a validated plan, every run", loc="left", pad=4)
    handles = [Line2D([], [], color=BLUE, marker="o", linestyle="none", markersize=4, label="f = 1"),
               Line2D([], [], color=ORANGE, marker="o", linestyle="none", markersize=4, label="f = 2"),
               Line2D([], [], color=INK2, marker="o", markerfacecolor="white", linestyle="none", markersize=4,
                      label="solver hit 30 s; plan accepted"),
               Line2D([], [], color=INK2, marker="X", linestyle="none", markersize=4.5,
                      label="solver hit 30 s; unresolved"),
               Line2D([], [], color=INK2, label="median without solving"),
               Line2D([], [], color=MUTED, linestyle="--", linewidth=1.2, label="median in all")]
    a.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.27), handlelength=1.8, fontsize=6,
             ncol=3, columnspacing=1.0)

    # (b) where the time goes: means over every run of a size, stacked (medians would hide the solver's tail)
    parts = [("parse_s", "parse and check input", BLUE), ("generate_s", "build candidate pool", ORANGE),
             ("solve_s", "solve (SCIP)", AQUA), ("validate_s", "validate plan", YELLOW)]
    xs = range(len(sizes))
    bottom = [0.0] * len(sizes)
    for field, label, color in parts:
        vals = [st.mean(float(r[field]) for r in rows if int(r["agents"]) == s) for s in sizes]
        b.bar(xs, vals, bottom=bottom, width=0.5, color=color, edgecolor="white", linewidth=1.0, label=label)
        bottom = [x + v for x, v in zip(bottom, vals)]
    for x, total in zip(xs, bottom):
        b.text(x, total + 0.4, f"{total:.1f} s", ha="center", va="bottom", color=INK2, fontsize=6.5)
    b.set_xticks(list(xs))
    b.set_xticklabels([f"{s:,}" for s in sizes])
    b.set_xlabel("agents")
    b.set_ylabel("mean time (s)")
    b.set_ylim(0, max(bottom) * 1.45)
    b.grid(axis="x", visible=False)
    b.set_title("(b) Where the time goes (mean of 12 runs)", loc="left", pad=4)
    b.legend(loc="upper left", fontsize=6.3, ncol=2, columnspacing=1.0)
    save(fig, out, "fig_e3_time")


# -- E3 (X25) ------------------------------------------------------------------------------------

# Task shares are ordered, so one hue light to dark (the palette's ordinal blue ramp, steps 250-700, validated
# with --ordinal), not categorical hues; 40% was added by DEC-140.
SHARE_COLOR = {10: "#86b6ef", 20: "#5594e6", 30: "#2f78d6", 40: "#1c5cab", 50: "#123f7a", 60: "#0a2550"}
DIST_STYLE = {"even": "-", "uneven": "--"}
RULE_COLOR = {"bounded": BLUE, "cheapest-anywhere": ORANGE, "cheapest-in-region": AQUA}
YEAR = 365.25 * 86400


def load(results, name):
    return list(csv.DictReader(open(os.path.join(results, name))))


def log_ticks(ax, axis, values):
    labels = [f"{v:,}" if v >= 1 else f"{v:g}" for v in values]
    if axis == "x":
        ax.set_xticks(values)
        ax.set_xticklabels(labels)
    else:
        ax.set_yticks(values)
        ax.set_yticklabels(labels)
    ax.minorticks_off()


def figure_e3(results, out):
    rows = load(results, "e3_hubs.csv")
    for r in rows:
        for k in ("agents", "task_percent", "width_km", "seed", "regions", "tasks"):
            r[k] = int(r[k])
        for k in ("total_s", "cluster_s", "parse_s", "generate_s", "solve_s", "validate_s"):
            r[k] = float(r[k])
    sizes = sorted({r["agents"] for r in rows})
    widths = sorted({r["width_km"] for r in rows})
    # The size whose batches vary the width: the largest one in X25, 1,000 agents in the extended grid (DEC-100).
    wide = max(a for a in sizes if len({r["width_km"] for r in rows if r["agents"] == a}) == len(widths))
    ticks = [x for x in sizes if x in (100, 200, 500, 1000, 2000)]
    shares = sorted({r["task_percent"] for r in rows})
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(7.0, 2.3), gridspec_kw={"wspace": 0.38, "width_ratios": [1, 1, 1]})

    # (a) time against the agent pool, at one region per city (150 km)
    for share in shares:
        color = SHARE_COLOR[share]
        for dist, style in DIST_STYLE.items():
            pts = [r for r in rows if r["task_percent"] == share and r["distribution"] == dist and r["width_km"] == 150]
            have = [s for s in sizes if any(r["agents"] == s for r in pts)]
            med = [st.median(r["total_s"] for r in pts if r["agents"] == s) for s in have]
            a.plot(have, med, color=color, linestyle=style, linewidth=1.3, zorder=3)
            a.scatter([r["agents"] * (0.95 if dist == "even" else 1.05) for r in pts], [r["total_s"] for r in pts],
                      s=6, color=color, alpha=0.5, linewidth=0, zorder=2)
    a.set_xscale("log")
    a.set_yscale("log")
    log_ticks(a, "x", ticks)
    log_ticks(a, "y", [0.1, 1, 10] + ([100] if max(r["total_s"] for r in rows) > 50 else []))
    a.set_xlabel("agents")
    a.set_ylabel("planning time (s)")
    a.set_title("(a) Pool size, 150 km", loc="left", pad=4)
    handles = [Line2D([], [], color=SHARE_COLOR[k], label=f"tasks {k}% of agents") for k in shares]
    handles += [Line2D([], [], color=INK2, linestyle=DIST_STYLE[d], label=f"{d} cities") for d in DIST_STYLE]
    a.legend(handles=handles, loc="upper left", fontsize=5.8, handlelength=1.8)

    # (b) time against the clustering width at 1,000 agents; each width's region count under it
    big = [r for r in rows if r["agents"] == wide]
    step = 0.6 / (2 * len(shares))                       # each share and kind of city its own offset within a width
    jitter = {(k, d): -0.3 + step * (2 * i + j + 0.5) for i, k in enumerate(shares) for j, d in enumerate(("even", "uneven"))}
    for r in big:
        x = widths.index(r["width_km"]) + jitter[r["task_percent"], r["distribution"]]
        color = SHARE_COLOR[r["task_percent"]]
        b.scatter(x, r["total_s"], s=10, zorder=3, linewidth=0.8,
                  facecolor=color if r["distribution"] == "even" else "white", edgecolor=color)
    b.set_yscale("log")
    log_ticks(b, "y", [2, 5, 10, 20, 50, 100])
    b.set_ylim(2, max(80, max(r["total_s"] for r in big) * 1.3))
    labels = []
    for w in widths:
        reg = [r["regions"] for r in big if r["width_km"] == w]
        labels.append(f"{w:,}\n{min(reg)}–{max(reg)}" if min(reg) != max(reg) else f"{w:,}\n{min(reg)}")
    b.set_xticks(range(len(widths)))
    b.set_xticklabels(labels, fontsize=6.2 if len(widths) <= 4 else 5.0)
    b.grid(axis="x", visible=False)
    b.set_xlabel("width limit (km) / regions")
    b.set_ylabel("planning time (s)")
    b.set_title(f"(b) Clustering, {wide:,} agents", loc="left", pad=4)
    b.legend(handles=[Line2D([], [], color=INK2, marker="o", linestyle="none", markersize=3.5, label="even"),
                      Line2D([], [], color=INK2, marker="o", markerfacecolor="white", linestyle="none", markersize=3.5,
                             label="uneven")], loc="upper right", fontsize=6)

    # (c) where the time goes, at 1,000 agents and 30% tasks, by width (means over seeds and distributions)
    parts = [("cluster_s", "cluster into regions", YELLOW), ("parse_s", "parse and check", BLUE),
             ("generate_s", "build candidate pool", ORANGE), ("solve_s", "solve (SCIP)", AQUA),
             ("validate_s", "validate", MUTED)]
    heavy = [r for r in big if r["task_percent"] == 30]
    bottom = [0.0] * len(widths)
    for field, label, color in parts:
        vals = [st.mean(r[field] for r in heavy if r["width_km"] == w) for w in widths]
        c.bar(range(len(widths)), vals, bottom=bottom, width=0.55, color=color, edgecolor="white", linewidth=1.0,
              label=label)
        bottom = [x + v for x, v in zip(bottom, vals)]
    for x, total in enumerate(bottom):
        c.text(x, total + 0.8, f"{total:.0f} s", ha="center", va="bottom", color=INK2, fontsize=6.3)
    c.set_xticks(range(len(widths)))
    c.set_xticklabels([f"{w:,}" for w in widths], fontsize=6.2 if len(widths) <= 4 else 5.0)
    c.set_xlabel("width limit (km)")
    c.set_ylabel("mean time (s)")
    c.set_ylim(0, max(bottom) * 1.25)
    c.grid(axis="x", visible=False)
    c.set_title(f"(c) Stages, {wide:,} agents, 30% tasks", loc="left", pad=4)
    c.legend(loc="upper right", fontsize=5.6, ncol=1, handlelength=1.2)
    save(fig, out, "fig_e3_scaling")
    figure_e3_baselines(results, out, rows)


def figure_e3_baselines(results, out, rows):
    brute = load(results, "e3_brute.csv")
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(7.0, 2.3), gridspec_kw={"wspace": 0.42})

    # (a) brute force against the bounded search: time against the number of possible committees
    done = [r for r in brute if r["exact_status"] == "PLANNED"]
    stopped = [r for r in brute if r["exact_status"] == "UNRESOLVED"]
    built = [(int(r["possible_committees"]), float(r["exact_generate_s"])) for r in done
             if float(r["exact_generate_s"]) > 0.5]
    rate = sum(n for n, _ in built) / sum(t for _, t in built)          # committees per second of pool building
    big_x = [float(r["possible_committees"]) for r in rows]
    for y, label in ((60, "1 minute"), (YEAR, "1 year"), (1000 * YEAR, "1,000 years")):
        a.axhline(y, color=GRID, linewidth=0.8, zorder=1)
        a.text(2e5, y * 2.2, label, color=MUTED, fontsize=5.6, va="bottom")
    a.scatter([int(r["possible_committees"]) for r in done], [float(r["exact_plan_s"]) for r in done], s=10,
              color=ORANGE, linewidth=0, zorder=3)
    a.scatter([int(r["possible_committees"]) for r in stopped], [float(r["exact_plan_s"]) for r in stopped], s=18,
              marker="X", color=ORANGE, edgecolor=INK, linewidth=0.4, zorder=4)
    a.scatter(big_x, [x / rate for x in big_x], s=10, facecolor="white", edgecolor=ORANGE, linewidth=0.8, zorder=3)
    a.scatter([int(r["possible_committees"]) for r in brute] + big_x,
              [float(r["bounded_plan_s"]) for r in brute] + [float(r["total_s"]) for r in rows],
              s=7, color=BLUE, linewidth=0, alpha=0.6, zorder=3)
    a.set_xscale("log")
    a.set_yscale("log")
    a.set_xlim(5e1, 3e19)
    a.set_ylim(5e-3, 1e20)
    a.set_xticks([1e2, 1e6, 1e10, 1e14, 1e18])
    a.set_yticks([1e-2, 1, 1e2, 1e4, 1e6, 1e8, 1e10, 1e12, 1e14, 1e16, 1e18])
    a.minorticks_off()
    a.set_xlabel("possible committees in the batch")
    a.set_ylabel("time (s)")
    a.set_title("(a) Brute force and the planner", loc="left", pad=4)
    a.legend(handles=[
        Line2D([], [], color=ORANGE, marker="o", linestyle="none", markersize=3.5, label="brute force"),
        Line2D([], [], color=ORANGE, marker="X", markeredgecolor=INK, markeredgewidth=0.4, linestyle="none",
               markersize=4.5, label="brute force, solver at 30 s"),
        Line2D([], [], color=ORANGE, marker="o", markerfacecolor="white", linestyle="none", markersize=3.5,
               label=f"brute force, lower bound ({rate:,.0f}/s)"),
        Line2D([], [], color=BLUE, marker="o", linestyle="none", markersize=3.5, label="planner (bounded search)")],
        loc="upper left", fontsize=5.4, handletextpad=0.3, borderaxespad=0.2)

    # (b) cost against the true optimum on the small batches where the method served every task; a second task share
    # (DEC-140) is drawn hollow, the planner's mean dashed
    TOP = 1.8
    sizes = sorted({int(r["agents"]) for r in done})
    brute_shares = sorted({int(r["task_percent"]) for r in done})
    offsets = {"bounded": -0.45, "cheapest-anywhere": 0.0, "cheapest-in-region": 0.45}
    names = {"bounded": "planner", "cheapest-anywhere": "cheapest anywhere", "cheapest-in-region": "cheapest in a region"}
    handles = []
    for method, color in RULE_COLOR.items():
        count = 0
        for k, share in enumerate(brute_shares):
            pts = []
            for r in done:
                if int(r["task_percent"]) != share:
                    continue
                if method == "bounded":
                    pts.append((int(r["agents"]), int(r["bounded_planned_cost"]) / int(r["exact_planned_cost"])))
                elif int(r[f"{method}_served"]) == int(r["tasks"]):
                    pts.append((int(r["agents"]), int(r[f"{method}_planned_cost"]) / int(r["exact_planned_cost"])))
            count += len(pts)
            hollow = k > 0
            shown = [(x, y) for x, y in pts if y <= TOP]
            clipped = [(x, y) for x, y in pts if y > TOP]
            b.scatter([x + offsets[method] for x, _ in shown], [y for _, y in shown], s=9, linewidth=0.7 if hollow else 0,
                      facecolor="white" if hollow else color, edgecolor=color, alpha=0.85, zorder=3)
            for x, y in clipped:                                        # above the axis: an arrow and the value
                b.scatter(x + offsets[method], TOP - 0.02, s=14, marker="^", linewidth=0.7 if hollow else 0,
                          facecolor="white" if hollow else color, edgecolor=color, zorder=3)
                b.text(x + offsets[method] - 0.4, TOP - 0.02, f"{y:.2f}", color=INK2, fontsize=5.4, va="center", ha="right")
            if method == "bounded":
                have = [s for s in sizes if any(x == s for x, _ in pts)]
                b.plot([s + offsets[method] for s in have], [st.mean(y for x, y in pts if x == s) for s in have],
                       color=color, linewidth=1.1, zorder=2, linestyle=(0, (3, 1.5)) if hollow else "-")
        handles.append(Line2D([], [], color=color, marker="o", linestyle="none", markersize=3.5,
                              label=f"{names[method]} ({count})"))
    if len(brute_shares) > 1:
        handles += [Line2D([], [], color=INK2, marker="o", linestyle="none", markersize=3.5,
                           markerfacecolor="white" if k else INK2, label=f"tasks {share}%")
                    for k, share in enumerate(brute_shares)]
    b.axhline(1, color=INK2, linewidth=0.8, zorder=1)
    b.set_xticks(sizes[::2])
    b.set_ylim(0.97, TOP)
    b.set_xlabel("agents" if len(brute_shares) > 1 else f"agents (tasks = {brute_shares[0]}%)")
    b.set_ylabel("plan cost ÷ optimum")
    b.set_title("(b) Against the optimum", loc="left", pad=4)
    b.legend(handles=handles, loc="upper right", fontsize=5.6, title=f"batches served in full, of {len(done)}",
             title_fontsize=5.6, handletextpad=0.3)

    # (c) naive rules at scale: share of tasks they serve, by task share (every batch at 150 km, 100-2,000 agents)
    w150 = [r for r in rows if r["width_km"] == 150]
    shares = sorted({r["task_percent"] for r in w150})
    for rule, offset in (("cheapest-anywhere", -0.6), ("cheapest-in-region", 0.6)):
        c.scatter([r["task_percent"] + offset for r in w150], [100 * int(r[f"{rule}_served"]) / r["tasks"] for r in w150],
                  s=6, color=RULE_COLOR[rule], alpha=0.25, linewidth=0, zorder=2)
        c.plot(shares, [st.mean(100 * int(r[f"{rule}_served"]) / r["tasks"] for r in w150 if r["task_percent"] == k)
                        for k in shares],
               color=RULE_COLOR[rule], linewidth=1.3, marker="o", markersize=3, zorder=3, label=names[rule])
    c.plot(shares, [100 * st.mean(r["status"] == "PLANNED" for r in w150 if r["task_percent"] == k) for k in shares],
           color=BLUE, linewidth=1.3, marker="o", markersize=3, zorder=3, label="planner")
    c.set_xticks(shares)
    c.set_xticklabels([f"{k}%" for k in shares])
    c.set_ylim(5 * int(min(100 * int(r[f"{rule}_served"]) / r["tasks"] for r in w150 for rule in names
                           if rule != "bounded") / 5) - 2, 101.5)
    c.set_xlim(shares[0] - 4, shares[-1] + 4)
    c.set_xlabel("tasks, % of agents")
    c.set_ylabel("tasks served (%)")
    c.set_title("(c) Tasks served, 100–2,000 agents", loc="left", pad=4)
    c.legend(loc="lower right", fontsize=5.6)
    save(fig, out, "fig_e3_baselines")


if __name__ == "__main__":
    results, out, *which = sys.argv[1:]
    os.makedirs(out, exist_ok=True)
    if not which or "e2" in which:
        figure_e2(results, out)
    if not which or "x23" in which:
        figure_x23(results, out)
    if not which or "e3" in which:
        figure_e3(results, out)
    if not which or "x24" in which:
        figure_x24(results, out)
