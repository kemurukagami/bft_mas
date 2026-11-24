"""Figures for the combined results report (throwaway; not recorded).

Style and the first four hues come from prototypes/paper_experiments/plot.py. Colors follow the method
everywhere: planner blue, compute-only orange, co-located aqua, Flow magenta;
the planner's greedy plan stays neutral ink with hollow markers and dashed lines. No scatter panel
mixes more than four hues, and every mixed set used in one panel passes the all-pairs check. Each method
also has its own marker, and lines carry direct labels.

Usage: python report_figs.py OUT_DIR
"""
import csv
import glob
import json
import os
import statistics as st
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
# Data: the reruns under the average-case cost model (DECISIONS DEC-102, DEC-103), X28 and X29 and the flows on them.
DATA = os.path.join(HERE, "results/avg")
PE = os.path.join(HERE, "..", "..", "prototypes/paper_experiments")
sys.path.insert(0, PE)
import plot                                                          # noqa: E402  (style, colors, helpers)
from plot import AQUA, BLUE, GRID, INK, INK2, MUTED, ORANGE, log_ticks   # noqa: E402
import matplotlib.pyplot as plt                                      # noqa: E402
from matplotlib.lines import Line2D                                  # noqa: E402
from matplotlib.transforms import blended_transform_factory          # noqa: E402

MAGENTA = "#e87ba4"
COLOR = {"planner": BLUE, "compute-only": ORANGE, "co-located": AQUA,
         "leader-region flow": MAGENTA, "greedy": INK}
MARK = {"planner": "o", "compute-only": "s", "co-located": "D", "leader-region flow": "^", "greedy": "o"}
NAME = {"planner": "planner", "compute-only": "compute-only", "co-located": "co-located",
        "leader-region flow": "Flow", "greedy": "planner's greedy plan"}
RULE = {"cheapest-anywhere": "compute-only", "cheapest-in-region": "co-located"}     # E3's names for E2's rules
SOPH = ("leader-region flow",)
E2_REC = os.path.join(PE, "results/avg_e2_plans.csv")
E2_SHARES = os.path.join(PE, "results/shares_e2_plans.csv")      # DEC-140: 40% and 60% of each pool


def save(fig, out, name):
    fig.savefig(os.path.join(out, f"{name}.png"), bbox_inches="tight", pad_inches=0.03, dpi=300)
    plt.close(fig)


def read(paths):
    """Rows of every matching CSV. A per-batch file written twice (two runners meeting on one batch) keeps only the
    first row of each method."""
    rows = []
    for p in sorted(glob.glob(paths)):
        seen = set()
        for r in csv.DictReader(open(p)):
            if r.get("method") == "method":                 # a header line from a second writer
                continue
            key = r.get("method") if "/flowreport/results/" in p else id(r)
            if key in seen:
                continue
            seen.add(key)
            rows.append(r)
    return rows


def num(r, k, f=float):
    v = r.get(k, "")
    return f(v) if v not in ("", None) else None


def handle(m, **kw):
    hollow = m == "greedy"
    return Line2D([], [], color=COLOR[m], marker=MARK[m], markersize=3.6, linewidth=1.2,
                  linestyle=(0, (3, 1.5)) if hollow else "-", markerfacecolor="white" if hollow else COLOR[m],
                  label=NAME[m], **kw)


def label_ends(ax, items, gap, log=False, x_factor=1.12, fontsize=6):
    """Direct labels at the right end of lines, nudged apart so none overlap. items: [(x, y, text)]."""
    import math
    f = (lambda v: math.log10(v)) if log else (lambda v: v)
    g = (lambda v: 10 ** v) if log else (lambda v: v)
    items = sorted(items, key=lambda t: f(t[1]))
    placed = []
    for x, y, text in items:
        v = f(y)
        if placed and v - placed[-1][1] < gap:
            v = placed[-1][1] + gap
        placed.append((x, v, text))
    shift = (max(0.0, placed[-1][1] - f(max(t[1] for t in items))) / 2) if placed else 0
    for x, v, text in placed:
        ax.text(x * x_factor, g(v - shift), text, color=INK2, fontsize=fontsize, va="center")



# ---- E3 recorded: the planner's own scaling, and brute force -----------------------------------------------------

E3_HUBS = os.path.join(DATA, "e3t/*.csv")     # the planner alone on 510 batches (e3_scaling.py)
E3_BRUTE = os.path.join(PE, "results/avg_e3_brute.csv")
# one hue (the planner's), light to dark by task share: the palette's ordinal blue ramp (40% added by DEC-140)
SHARE = {10: "#86b6ef", 20: "#5594e6", 30: "#2f78d6", 40: "#1c5cab", 50: "#123f7a", 60: "#0a2550"}
E3_SHARES = os.path.join(PE, "results/shares_e3_hubs.csv")      # DEC-140: 40% tasks, the planner alone
DIST = {"even": "-", "uneven": (0, (3, 1.5))}


def hubs():
    rows = read(E3_HUBS) + read(E3_SHARES)
    for r in rows:
        for k in ("agents", "task_percent", "width_km", "seed", "regions", "tasks"):
            r[k] = int(r[k])
        for k in ("total_s", "cluster_s", "parse_s", "generate_s", "solve_s", "validate_s"):
            r[k] = float(r[k])
    return rows


T975 = 1.959964


def t975(df):
    """The t distribution's 97.5% point (Cornish-Fisher expansion; within 1e-4 of the exact value from 20 degrees of freedom)."""
    z = T975
    return (z + (z ** 3 + z) / (4 * df) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * df ** 2)
            + (3 * z ** 7 + 19 * z ** 5 + 17 * z ** 3 - 15 * z) / (384 * df ** 3))


def fit(points):
    """Least squares of log10(time) on log10(agents) over single batches: time grows as agents to the power `slope`.
    Returns the slope with its 95% confidence interval, the intercept and the number of batches."""
    import math
    xs = [math.log10(a) for a, _ in points]
    ys = [math.log10(t) for _, t in points]
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    intercept = my - slope * mx
    residual = sum((y - intercept - slope * x) ** 2 for x, y in zip(xs, ys))
    half = t975(n - 2) * math.sqrt(residual / (n - 2) / sxx)
    return dict(slope=slope, lo=slope - half, hi=slope + half, intercept=intercept, n=n)


def figure_planner_time(out):
    import math
    rows = hubs()
    w150 = [r for r in rows if r["width_km"] == 150]
    sizes = sorted({r["agents"] for r in w150})
    big = [r for r in rows if r["agents"] == 1000]
    widths = sorted({r["width_km"] for r in big})
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.0, 2.75), gridspec_kw={"wspace": 0.28, "width_ratios": [1.3, 1]})
    hs = []
    shares = sorted({r["task_percent"] for r in w150})
    for share in shares:
        color = SHARE[share]
        pts = [r for r in w150 if r["task_percent"] == share]
        for dist in DIST:
            mine = [r for r in pts if r["distribution"] == dist]
            off = (1 + 0.05 * (shares.index(share) - (len(shares) - 1) / 2)) * (0.985 if dist == "even" else 1.015)
            a.scatter([r["agents"] * off for r in mine], [r["total_s"] for r in mine], s=5, linewidth=0.5, alpha=0.55,
                      zorder=2, facecolor=color if dist == "even" else "white", edgecolor=color)
        med = [st.median(r["total_s"] for r in pts if r["agents"] == x) for x in sizes]
        a.plot(sizes, med, color=color, linewidth=1.3, marker="o", markersize=2.6, zorder=3)
        for lo, hi in ((sizes[0], 500), (500, sizes[-1])):         # the growth rate below and above 500 agents
            f = fit([(r["agents"], r["total_s"]) for r in pts if lo <= r["agents"] <= hi])
            a.plot([lo, hi], [10 ** (f["intercept"] + f["slope"] * math.log10(x)) * 0.8 for x in (lo, hi)], color=INK2,
                   linewidth=0.8, linestyle=(0, (1, 1.6)), zorder=4)
            if share == 10:
                mid = (lo * hi) ** 0.5
                a.text(mid, 10 ** (f["intercept"] + f["slope"] * math.log10(mid)) * 0.5, f"slope {f['slope']:.1f}",
                       color=INK2, fontsize=5.8, ha="left", va="top")
        hs.append(Line2D([], [], color=color, marker="o", markersize=3, label=f"tasks {share}% of agents"))
    hs.append(Line2D([], [], color=INK2, linewidth=0.8, linestyle=(0, (1, 1.6)),
                  label="fitted power law, drawn 20% low"))
    hs.append(Line2D([], [], color=INK2, marker="o", linestyle="none", markersize=3, label="one batch, even cities"))
    hs.append(Line2D([], [], color=INK2, marker="o", markerfacecolor="white", linestyle="none", markersize=3,
                     label="one batch, uneven cities"))
    a.set_xscale("log")
    a.set_yscale("log")
    log_ticks(a, "x", [100, 200, 300, 500, 1000, 2000])
    log_ticks(a, "y", [0.1, 1, 10, 100])
    a.set_xlabel("agents (150 km regions)")
    a.set_ylabel("planning time (s)")
    a.set_title("(a) Time against agents", loc="left", pad=4)
    a.legend(handles=hs, loc="upper left", fontsize=5.6, handlelength=1.8, borderaxespad=0.3, labelspacing=0.35)
    big_shares = sorted({r["task_percent"] for r in big})
    step = 0.6 / (2 * len(big_shares))
    jitter = {(k, d): -0.3 + step * (2 * i + j + 0.5) for i, k in enumerate(big_shares) for j, d in enumerate(("even", "uneven"))}
    for r in big:
        x = widths.index(r["width_km"]) + jitter[r["task_percent"], r["distribution"]]
        color = SHARE[r["task_percent"]]
        b.scatter(x, r["total_s"], s=10, zorder=3, linewidth=0.8,
                  facecolor=color if r["distribution"] == "even" else "white", edgecolor=color)
    b.set_yscale("log")
    log_ticks(b, "y", [2, 3, 5, 10, 20, 50])
    b.set_ylim(2, max(r["total_s"] for r in big) * 1.3)
    labels = []
    for w in widths:
        reg = [r["regions"] for r in big if r["width_km"] == w]
        labels.append(f"{w:,}\n{min(reg)}–{max(reg)}" if min(reg) != max(reg) else f"{w:,}\n{min(reg)}")
    b.set_xticks(range(len(widths)))
    b.set_xticklabels(labels, fontsize=5.8)
    b.grid(axis="x", visible=False)
    b.set_xlabel("region width limit, km (and the regions it gives)")
    b.set_title("(b) 1,000 agents, by region width", loc="left", pad=4)
    b.legend(handles=[Line2D([], [], color=INK2, marker="o", linestyle="none", markersize=3.5, label="even cities"),
                      Line2D([], [], color=INK2, marker="o", markerfacecolor="white", linestyle="none", markersize=3.5,
                             label="uneven cities")], loc="upper right", fontsize=5.8)
    save(fig, out, "fig_planner_time")


def stages_table():
    rows = [r for r in hubs() if r["agents"] == 1000 and r["task_percent"] == 30]
    out = []
    for w in sorted({r["width_km"] for r in rows}):
        g = [r for r in rows if r["width_km"] == w]
        out.append(dict(width=w, regions=(min(r["regions"] for r in g), max(r["regions"] for r in g)),
                        **{k: st.mean(r[k] for r in g) for k in ("cluster_s", "parse_s", "generate_s", "solve_s",
                                                                 "validate_s", "total_s")}))
    return out


# ---- E3: time of every method ----------------------------------------------------------------------------------

def figure_time(out):
    rows = read(os.path.join(DATA, "e3/scale_*.csv"))
    for r in rows:
        r["method"] = RULE.get(r["method"], r["method"])
    methods = ("planner", "leader-region flow")
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.0, 2.6), gridspec_kw={"wspace": 0.32, "width_ratios": [1.15, 1]})

    # (a) 150 km, against agents
    pts = [r for r in rows if r["width_km"] == "150"]
    sizes = sorted({int(r["agents"]) for r in pts})
    offs = {"planner": 0.98, "leader-region flow": 1.02}
    ends = []
    for m in methods:
        mine = [r for r in pts if r["method"] == m]
        a.scatter([int(r["agents"]) * offs[m] for r in mine], [float(r["seconds"]) for r in mine], s=5,
                  color=COLOR[m], marker=MARK[m], alpha=0.35, linewidth=0, zorder=2)
        med = [st.median(float(r["seconds"]) for r in mine if int(r["agents"]) == s) for s in sizes]
        a.plot(sizes, med, color=COLOR[m], marker=MARK[m], markersize=3.4, linewidth=1.3, zorder=3)
        ends.append((sizes[-1], med[-1], NAME[m]))
    a.set_xscale("log")
    a.set_yscale("log")
    label_ends(a, ends, gap=0.17, log=True)
    log_ticks(a, "x", [100, 200, 300, 500, 1000])
    log_ticks(a, "y", [0.01, 0.1, 1, 10, 100])
    a.set_xlim(85, 2300)
    a.set_xlabel("agents (150 km regions; tasks 10–30% of agents)")
    a.set_ylabel("time to plan (s)")
    a.set_title("(a) Time against agents", loc="left", pad=4)

    # (b) 1,000 agents, against the region width
    pts = [r for r in rows if r["agents"] == "1000"]
    widths = sorted({r["width_km"] for r in pts}, key=int)
    regions = {w: (min(int(r["regions"]) for r in pts if r["width_km"] == w), max(int(r["regions"]) for r in pts if r["width_km"] == w)) for w in widths}
    dx = {"planner": -0.12, "leader-region flow": 0.12}
    for m in methods:
        mine = [r for r in pts if r["method"] == m]
        for i, w in enumerate(widths):
            ys = [float(r["seconds"]) for r in mine if r["width_km"] == w]
            if not ys:
                continue
            b.scatter([i + dx[m]] * len(ys), ys, s=5, color=COLOR[m], marker=MARK[m], alpha=0.35, linewidth=0, zorder=2)
            b.scatter([i + dx[m]], [st.median(ys)], s=18, color=COLOR[m], marker=MARK[m], edgecolor="white",
                      linewidth=0.6, zorder=3)
    b.set_yscale("log")
    log_ticks(b, "y", [1, 10, 100])
    b.set_xticks(range(len(widths)))
    b.set_xticklabels([f"{int(w):,}\n" + (f"{regions[w][0]}–{regions[w][1]}" if regions[w][0] != regions[w][1] else f"{regions[w][0]}") for w in widths], fontsize=5.8)
    b.grid(axis="x", visible=False)
    b.set_xlabel("region width limit, km (and the regions it gives)")
    b.set_title("(b) 1,000 agents, by region width", loc="left", pad=4)
    fig.legend(handles=[handle(m) for m in methods], loc="upper center", ncol=len(methods), bbox_to_anchor=(0.5, 1.06), fontsize=6.6)
    save(fig, out, "fig_time_methods")


# ---- E3: against the optimum, and tasks served -----------------------------------------------------------------

def figure_optimum(out):
    small = read(os.path.join(DATA, "e3/small_*.csv"))
    for r in small:
        r["method"] = RULE.get(r["method"], r["method"])
    known = {(r["agents"], r["distribution"], r["seed"]) for r in small if r["method"] == "optimum" and r["status"] == "PLANNED"}
    optimum = {(r["agents"], r["distribution"], r["seed"]): int(r["planned_cost"]) for r in small
               if r["method"] == "optimum" and r["status"] == "PLANNED"}
    methods = ("planner", "leader-region flow", "compute-only", "co-located")
    fig, (z, a, b) = plt.subplots(1, 3, figsize=(7.8, 2.8), gridspec_kw={"wspace": 0.5, "width_ratios": [0.85, 1.45, 0.9]})
    # (a) brute force against the planner (recorded E3 data): time against the number of possible committees
    brute = read(E3_BRUTE)
    done = [r for r in brute if r["exact_status"] == "PLANNED"]
    stopped = [r for r in brute if r["exact_status"] == "UNRESOLVED"]
    built = [(int(r["possible_committees"]), float(r["exact_generate_s"])) for r in done if float(r["exact_generate_s"]) > 0.5]
    rate = sum(n for n, _ in built) / sum(t for _, t in built)
    big = [r for r in hubs() if r["width_km"] == 150]
    big_x = [float(r["possible_committees"]) for r in big]
    YEAR = 365.25 * 86400
    for y, label in ((60, "1 minute"), (YEAR, "1 year"), (1000 * YEAR, "1,000 years")):
        z.axhline(y, color=GRID, linewidth=0.8, zorder=1)
        z.text(1e2, y * 2.2, label, color=MUTED, fontsize=5.4, va="bottom")
    z.scatter([int(r["possible_committees"]) for r in done], [float(r["exact_plan_s"]) for r in done], s=9, color=INK,
              linewidth=0, zorder=3)
    z.scatter([int(r["possible_committees"]) for r in stopped], [float(r["exact_plan_s"]) for r in stopped], s=16,
              marker="X", color=INK, linewidth=0, zorder=4)
    z.scatter(big_x, [x / rate for x in big_x], s=9, facecolor="white", edgecolor=INK, linewidth=0.7, zorder=3)
    z.scatter([int(r["possible_committees"]) for r in brute] + big_x,
              [float(r["bounded_plan_s"]) for r in brute] + [r["total_s"] for r in big], s=6, color=BLUE, linewidth=0,
              alpha=0.6, zorder=3)
    z.set_xscale("log")
    z.set_yscale("log")
    z.set_xlim(5e1, 2e22)
    z.set_ylim(5e-3, 1e20)
    z.set_xticks([1e2, 1e6, 1e10, 1e14, 1e18, 1e22])
    z.set_yticks([1e-2, 1, 1e2, 1e4, 1e6, 1e8, 1e10, 1e12, 1e14, 1e16, 1e18])
    z.minorticks_off()
    z.set_xlabel("possible committees in the batch")
    z.set_ylabel("time (s)")
    z.set_title("(a) Brute force and the planner", loc="left", pad=4)
    z.legend(handles=[
        Line2D([], [], color=INK, marker="o", linestyle="none", markersize=3.2, label="brute force"),
        Line2D([], [], color=INK, marker="X", linestyle="none", markersize=4, label="brute force, solver stopped at 30 s"),
        Line2D([], [], color=INK, marker="o", markerfacecolor="white", linestyle="none", markersize=3.2,
               label="brute force, lower bound"),
        Line2D([], [], color=BLUE, marker="o", linestyle="none", markersize=3.2, label="planner")],
        loc="upper left", fontsize=4.9, handletextpad=0.3, borderaxespad=0.2)
    TOP = 1.5
    counts = []
    for i, m in enumerate(methods):
        ys = []
        for r in small:
            k = (r["agents"], r["distribution"], r["seed"])
            if r["method"] == m and k in known and r["served"] == r["tasks"]:
                ys.append(int(r["planned_cost"]) / optimum[k])
        jitter = [((j * 0.618) % 1 - 0.5) * 0.36 for j in range(len(ys))]
        shown = [(i + d, y) for d, y in zip(jitter, ys) if y <= TOP]
        a.scatter([x for x, _ in shown], [y for _, y in shown], s=7, color=COLOR[m], marker=MARK[m], alpha=0.7,
                  linewidth=0, zorder=3)
        over = sorted(y for y in ys if y > TOP)
        if ys and st.mean(ys) <= TOP:
            a.plot([i - 0.25, i + 0.25], [st.mean(ys)] * 2, color=INK, linewidth=1.1, zorder=4)
        counts.append((len(ys), len(over), over[-1] if over else None))
    a.axhline(1, color=INK2, linewidth=0.8, zorder=1)
    a.set_xticks(range(len(methods)))
    short = {"planner": "planner", "leader-region flow": "Flow",
             "compute-only": "compute-\nonly", "co-located": "co-\nlocated"}
    a.set_xticklabels([f"{short[m]}\n{n}/{len(known)}" + (f"\n{k} above {TOP}\n(up to {w:.2f})" if k else "")
                       for m, (n, k, w) in zip(methods, counts)], fontsize=5.4)
    a.grid(axis="x", visible=False)
    a.set_ylim(0.975, TOP)
    a.set_ylabel("plan cost ÷ optimum")
    a.set_title("(b) Against the optimum, 10–26 agents", loc="left", pad=4)

    rows = [r for r in read(os.path.join(DATA, "e3/scale_*.csv")) if r["width_km"] == "150"]
    for r in rows:
        r["method"] = RULE.get(r["method"], r["method"])
    sizes = sorted({int(r["agents"]) for r in rows})
    ends = []
    lines = (("planner", "served"), ("compute-only", "served"), ("co-located", "served"),
             ("leader-region flow", "served_alone"))
    for m, field in lines:
        mine = [r for r in rows if r["method"] == m]
        ys = [st.mean(100 * int(r[field]) / int(r["tasks"]) for r in mine if int(r["agents"]) == s) for s in sizes]
        b.plot(sizes, ys, color=COLOR[m], marker=MARK[m], markersize=3.4, linewidth=1.3, zorder=3,
               linestyle="-" if field == "served" else (0, (4, 1.5)))
        ends.append((sizes[-1], ys[-1], NAME[m] + ("" if field == "served" else ", on its own")))
    label_ends(b, ends, gap=0.9, fontsize=5.6)
    b.set_xscale("log")
    log_ticks(b, "x", [100, 300, 1000])
    b.set_xlim(85, 3600)
    b.set_ylim(85, 101)
    b.set_xlabel("agents (150 km regions)")
    b.set_ylabel("tasks served (%)")
    b.set_title("(c) Tasks served at scale", loc="left", pad=4)
    save(fig, out, "fig_optimum")


# ---- E2: cost against the planner -------------------------------------------------------------------------------

def e2_rows():
    rec = [r for r in read(E2_REC) + read(E2_SHARES) if r["method"] in ("greedy", "compute-only", "co-located", "planner")]
    new = [r for r in read(os.path.join(DATA, "e2/*.csv"))]
    for r in rec + new:
        for k in ("agents", "tasks", "seed", "message_factor"):
            r[k] = int(r[k])
    return rec, new


def cell_axis(ax, cells, pools, groups, label=True):
    ax.set_xticks(range(len(cells)))
    ax.set_xticklabels([str(t) for _, t in cells], fontsize=4.9)
    ax.set_xlim(-0.6, len(cells) - 0.4)
    ax.grid(axis="x", visible=False)
    under = blended_transform_factory(ax.transData, ax.transAxes)
    for p, idx in zip(pools, groups):
        ax.text(st.mean(idx), -0.115, f"{p:,}", transform=under, ha="center", va="top", fontsize=6.2, color=INK,
                fontweight="bold")
        if idx[0] > 0:
            ax.axvline(idx[0] - 0.5, color=GRID, linewidth=0.8, zorder=1)
    if label == "own":
        ax.set_xlabel("tasks (upper row) in a pool of agents (lower row, bold)", labelpad=12, fontsize=6.4)


def figure_e2_cost(out):
    rec, new = e2_rows()
    cells = sorted({(r["agents"], r["tasks"]) for r in rec})
    pools = sorted({a for a, _ in cells})
    groups = [[i for i, c in enumerate(cells) if c[0] == p] for p in pools]
    xs = {c: i for i, c in enumerate(cells)}
    factors = (1, 10, 100)
    fig, grid = plt.subplots(2, 3, figsize=(7.8, 4.8), gridspec_kw={"wspace": 0.26, "hspace": 0.62})
    for row, (source, methods) in enumerate(((rec, ("greedy", "compute-only", "co-located")), (new, SOPH))):
        offsets = dict(zip(methods, (0.0,) if len(methods) == 1 else (-0.22, 0.0, 0.22)))
        for col, f in enumerate(factors):
            ax = grid[row][col]
            for m in methods:
                pts = [r for r in source if r["method"] == m and r["message_factor"] == f and r["planner_same_tasks"]
                       and r["planned_cost"]]
                ratio = lambda r: float(r["planned_cost"]) / float(r["planner_same_tasks"])
                ax.scatter([xs[r["agents"], r["tasks"]] + offsets[m] for r in pts], [ratio(r) for r in pts], s=4,
                           color=COLOR[m], marker=MARK[m], alpha=0.4, linewidth=0, zorder=2)
                med = [(i, st.median(ratio(r) for r in pts if (r["agents"], r["tasks"]) == c)) for i, c in enumerate(cells)
                       if any((r["agents"], r["tasks"]) == c for r in pts)]
                hollow = m == "greedy"
                ax.scatter([i + offsets[m] for i, _ in med], [y for _, y in med], s=13, marker=MARK[m],
                           facecolor="white" if hollow else COLOR[m], edgecolor=COLOR[m] if hollow else "white",
                           linewidth=0.8 if hollow else 0.5, zorder=3)
            ax.axhline(1, color=INK2, linewidth=0.8, zorder=1)
            ax.set_title(f"({'abcdef'[row * 3 + col]}) messages × {f}", loc="left", pad=3)
            if col == 0:
                ax.set_ylabel("cost ÷ planner's (same tasks)")
            cell_axis(ax, cells, pools, groups, label=False)
        lo = min(min(a.get_ylim()[0] for a in grid[row]), 0.97)
        hi = max(a.get_ylim()[1] for a in grid[row])
        for a in grid[row]:
            a.set_ylim(lo, hi)
    fig.legend(handles=[handle(m) for m in ("greedy", "compute-only", "co-located")], loc="upper center", ncol=3,
               bbox_to_anchor=(0.5, 1.0), fontsize=6.4, title="simple rules (row 1)", title_fontsize=6.2)
    fig.legend(handles=[handle(m) for m in SOPH], loc="upper center", ncol=1, bbox_to_anchor=(0.5, 0.505), fontsize=6.4,
               title="Flow (row 2)", title_fontsize=6.2)
    fig.supxlabel("tasks (upper row of labels) in a pool of agents (lower row, bold)", fontsize=6.6, y=0.015, color=INK2)
    save(fig, out, "fig_e2_cost")


def figure_e2_time(out):
    rec, new = e2_rows()
    cells = sorted({(r["agents"], r["tasks"]) for r in rec})
    pools = sorted({a for a, _ in cells})
    groups = [[i for i, c in enumerate(cells) if c[0] == p] for p in pools]
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(7.8, 2.6), gridspec_kw={"wspace": 0.3})
    for ax, source, methods, title in ((a, rec, ("planner", "greedy", "compute-only", "co-located"), "(a) Recorded E2 run"),
                                       (b, new, ("planner", "leader-region flow"),
                                        "(b) This run, same batches")):
        for m in methods:
            pts = [r for r in source if r["method"] == m]
            have = [i for i, cl in enumerate(cells) if any((r["agents"], r["tasks"]) == cl for r in pts)]
            secs = {i: [float(r["seconds"]) for r in pts if (r["agents"], r["tasks"]) == cells[i]] for i in have}
            ax.vlines(have, [min(secs[i]) for i in have], [max(secs[i]) for i in have], color=COLOR[m], linewidth=0.9,
                      alpha=0.45, zorder=2)
            for g in groups:
                idx = [i for i in g if i in have]
                hollow = m == "greedy"
                ax.plot(idx, [st.median(secs[i]) for i in idx], color=COLOR[m], marker=MARK[m], markersize=2.8,
                        linewidth=1.1, zorder=3, linestyle=(0, (3, 1.5)) if hollow else "-",
                        markerfacecolor="white" if hollow else COLOR[m])
        ax.set_yscale("log")
        log_ticks(ax, "y", [0.01, 0.1, 1, 10, 100])
        ax.set_ylim(0.004, 200)
        ax.set_title(title, loc="left", pad=3)
        cell_axis(ax, cells, pools, groups, label=False)
        ax.legend(handles=[handle(m) for m in methods], loc="upper left", fontsize=5.4, handlelength=1.6)
    a.set_ylabel("time to plan (s)")
    # (c) tasks served, messages x 1
    for m, source in (("compute-only", rec), ("co-located", rec), ("leader-region flow", new)):
        pts = [r for r in source if r["method"] == m and r["message_factor"] == 1]
        have = [i for i, cl in enumerate(cells) if any((r["agents"], r["tasks"]) == cl for r in pts)]
        for g in groups:
            idx = [i for i in g if i in have]
            c.plot(idx, [st.mean(100 * int(r["served"]) / r["tasks"] for r in pts if (r["agents"], r["tasks"]) == cells[i])
                         for i in idx], color=COLOR[m], marker=MARK[m], markersize=2.8, linewidth=1.1, zorder=3)
    served = [100 * int(r["served"]) / r["tasks"] for r in rec if r["message_factor"] == 1]
    c.set_ylim(min(84, 5 * int(min(served) / 5) - 1), 101.5)
    c.set_ylabel("tasks served (%)")
    c.set_title("(c) Tasks served, messages × 1", loc="left", pad=3)
    cell_axis(c, cells, pools, groups, label=False)
    c.legend(handles=[handle(m) for m in ("compute-only", "co-located", "leader-region flow")],
             loc="lower left", fontsize=5.4, handlelength=1.6)
    fig.supxlabel("tasks (upper row of labels) in a pool of agents (lower row, bold)", fontsize=6.6, y=-0.09, color=INK2)
    save(fig, out, "fig_e2_time")


# ---- edge cases -------------------------------------------------------------------------------------------------

def figure_edge(out):
    d = json.load(open(os.path.join(HERE, "page_tables_avg.json")))
    key = {"planner": "planner", "leader-region flow": "fair"}
    rows = d["S_by_case"]
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.2, 4.4), gridspec_kw={"wspace": 0.95, "width_ratios": [1, 0.85]})
    TOP = 20.0
    dy = {"planner": -0.12, "leader-region flow": 0.12}
    for i, r in enumerate(rows):
        for m, k in key.items():
            c = r[k]
            if c["plans"] == 0 or c["above"] is None:
                continue
            x, y = min(c["above"], TOP), i + dy[m]
            full = c["plans"] == c["feasible"]
            a.scatter([x], [y], s=12, marker=MARK[m], facecolor=COLOR[m] if full else "white", edgecolor=COLOR[m],
                      linewidth=0.8, zorder=3)
            if c["above"] > TOP:                       # the planner's label above its marker, Flow's below
                a.text(TOP + 0.4, y, f"{c['above']:.0f}%", fontsize=5.2, color=INK2,
                       va="bottom" if m == "planner" else "top")
        if i % 2 == 0:
            a.axhspan(i - 0.5, i + 0.5, color="#f4f4f1", zorder=0, linewidth=0)
    a.set_yticks(range(len(rows)))
    a.set_yticklabels([r["label"] for r in rows], fontsize=5.6)
    a.set_ylim(len(rows) - 0.5, -0.5)
    a.set_xlim(-0.5, TOP + 3.2)
    a.set_xticks([0, 5, 10, 15, 20])
    a.set_xlabel("average cost above the optimum (%)")
    a.grid(axis="y", visible=False)
    a.set_title("(a) 16 agents, against the optimum", loc="left", pad=4)

    rows = d["M_by_case"]
    key = {"leader-region flow": "fair"}
    dy = {"leader-region flow": 0.0}
    LO, HI = 0.66, 1.12
    for i, r in enumerate(rows):
        for m, k in key.items():
            c = r[k]
            if c["plans"] == 0 or c["ratio"] is None:
                continue
            x, y = min(max(c["ratio"], LO), HI), i + dy[m]
            full = c["plans"] == c["n"]
            b.scatter([x], [y], s=12, marker=MARK[m], facecolor=COLOR[m] if full else "white", edgecolor=COLOR[m],
                      linewidth=0.8, zorder=3)
            if c["ratio"] > HI:
                b.text(HI + 0.004, y, f"{c['ratio']:.2f}", fontsize=5.2, color=INK2, va="center")
            if c["ratio"] < LO:
                b.text(LO - 0.004, y, f"{c['ratio']:.2f}", fontsize=5.2, color=INK2, va="center", ha="right")
        if i % 2 == 0:
            b.axhspan(i - 0.5, i + 0.5, color="#f4f4f1", zorder=0, linewidth=0)
    b.axvline(1, color=INK2, linewidth=0.8, zorder=1)
    b.set_yticks(range(len(rows)))
    b.set_yticklabels([r["label"] for r in rows], fontsize=5.6)
    b.set_ylim(len(rows) - 0.5, -0.5)
    b.set_xlim(LO - 0.035, HI + 0.035)
    b.set_xticks([0.7, 0.8, 0.9, 1.0, 1.1])
    b.set_xlabel("cost ÷ today's planner's (mean of 3 batches)")
    b.grid(axis="y", visible=False)
    b.set_title("(b) 200 agents, against the planner", loc="left", pad=4)
    hs = [handle(m) for m in ("planner", "leader-region flow")]
    hs.append(Line2D([], [], color=INK2, marker="o", markerfacecolor="white", linestyle="none", markersize=3.6,
                     label="hollow: planned only some batches"))
    fig.legend(handles=[Line2D([], [], color=COLOR[m], marker=MARK[m], linestyle="none", markersize=3.8, label=NAME[m])
                        for m in ("planner", "leader-region flow")] + hs[-1:],
               loc="upper center", ncol=3, bbox_to_anchor=(0.5, 0.985), fontsize=6.2)
    save(fig, out, "fig_edge")


if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    which = sys.argv[2:] or ["planner_time", "time", "optimum", "e2_cost", "e2_time", "edge"]
    for w in which:
        globals()[f"figure_{w}"](out)
        print("drew", w, flush=True)
