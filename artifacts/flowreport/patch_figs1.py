"""One-off edit of report_figs.py: the planner-time figure, a stages table, and the brute-force panel."""
p = "report_figs.py"
s = open(p).read()
new_funcs = '''
# ---- E3 recorded: the planner's own scaling, and brute force -----------------------------------------------------

E3_HUBS = "/path/to/bft_mas/prototypes/paper_experiments/results/e3_hubs.csv"
E3_BRUTE = "/path/to/bft_mas/prototypes/paper_experiments/results/e3_brute.csv"
SHARE = {10: "#86b6ef", 20: "#2a78d6", 30: "#104281"}          # one hue (the planner's), light to dark by task share
DIST = {"even": "-", "uneven": (0, (3, 1.5))}


def hubs():
    rows = read(E3_HUBS)
    for r in rows:
        for k in ("agents", "task_percent", "width_km", "seed", "regions", "tasks"):
            r[k] = int(r[k])
        for k in ("total_s", "cluster_s", "parse_s", "generate_s", "solve_s", "validate_s"):
            r[k] = float(r[k])
    return rows


def figure_planner_time(out):
    rows = hubs()
    sizes = sorted({r["agents"] for r in rows})
    widths = sorted({r["width_km"] for r in rows})
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.0, 2.5), gridspec_kw={"wspace": 0.3})
    for share, color in SHARE.items():
        for dist, style in DIST.items():
            pts = [r for r in rows if r["task_percent"] == share and r["distribution"] == dist and r["width_km"] == 150]
            med = [st.median(r["total_s"] for r in pts if r["agents"] == s) for s in sizes]
            a.plot(sizes, med, color=color, linestyle=style, linewidth=1.3, marker="o", markersize=2.6, zorder=3)
            a.scatter([r["agents"] * (0.95 if dist == "even" else 1.05) for r in pts], [r["total_s"] for r in pts],
                      s=5, color=color, alpha=0.45, linewidth=0, zorder=2)
    a.set_xscale("log")
    a.set_yscale("log")
    log_ticks(a, "x", sizes)
    log_ticks(a, "y", [0.1, 1, 10])
    a.set_xlabel("agents (150 km regions)")
    a.set_ylabel("planning time (s)")
    a.set_title("(a) Time against agents", loc="left", pad=4)
    hs = [Line2D([], [], color=SHARE[k], marker="o", markersize=3, label=f"tasks {k}% of agents") for k in SHARE]
    hs += [Line2D([], [], color=INK2, linestyle=DIST[d], label=f"{d} cities") for d in DIST]
    a.legend(handles=hs, loc="upper left", fontsize=5.8, handlelength=2.0)
    big = [r for r in rows if r["agents"] == max(sizes)]
    jitter = {(10, "even"): -0.27, (10, "uneven"): -0.18, (20, "even"): -0.05, (20, "uneven"): 0.04,
              (30, "even"): 0.17, (30, "uneven"): 0.26}
    for r in big:
        x = widths.index(r["width_km"]) + jitter[r["task_percent"], r["distribution"]]
        color = SHARE[r["task_percent"]]
        b.scatter(x, r["total_s"], s=10, zorder=3, linewidth=0.8,
                  facecolor=color if r["distribution"] == "even" else "white", edgecolor=color)
    b.set_yscale("log")
    log_ticks(b, "y", [2, 5, 10, 20, 50])
    b.set_ylim(2, 80)
    labels = []
    for w in widths:
        reg = [r["regions"] for r in big if r["width_km"] == w]
        labels.append(f"{w:,} km\\n{min(reg)}–{max(reg)} regions" if min(reg) != max(reg) else f"{w:,} km\\n{min(reg)} regions")
    b.set_xticks(range(len(widths)))
    b.set_xticklabels(labels, fontsize=6)
    b.grid(axis="x", visible=False)
    b.set_xlabel("region width limit")
    b.set_title(f"(b) {max(sizes):,} agents, by region width", loc="left", pad=4)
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
'''
marker = "# ---- E3: time of every method"
assert s.count(marker) == 1
s = s.replace(marker, new_funcs + "\n\n" + marker, 1)

old_head = '''    methods = ("planner", "first flow", "leader-region flow", "seeded ILP", "compute-only", "co-located")
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.0, 2.7), gridspec_kw={"wspace": 0.3, "width_ratios": [1.25, 1]})'''
new_head = '''    methods = ("planner", "first flow", "leader-region flow", "seeded ILP", "compute-only", "co-located")
    fig, (z, a, b) = plt.subplots(1, 3, figsize=(7.4, 2.7), gridspec_kw={"wspace": 0.42, "width_ratios": [0.9, 1.25, 0.95]})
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
    z.set_xlim(5e1, 3e19)
    z.set_ylim(5e-3, 1e20)
    z.set_xticks([1e2, 1e6, 1e10, 1e14, 1e18])
    z.set_yticks([1e-2, 1, 1e2, 1e4, 1e6, 1e8, 1e10, 1e12, 1e14, 1e16, 1e18])
    z.minorticks_off()
    z.set_xlabel("possible committees in the batch")
    z.set_ylabel("time (s)")
    z.set_title("(a) Brute force and the planner", loc="left", pad=4)
    z.legend(handles=[
        Line2D([], [], color=INK, marker="o", linestyle="none", markersize=3.2, label="brute force"),
        Line2D([], [], color=INK, marker="X", linestyle="none", markersize=4, label="brute force, solver stopped at 30 s"),
        Line2D([], [], color=INK, marker="o", markerfacecolor="white", linestyle="none", markersize=3.2,
               label=f"brute force, lower bound ({rate:,.0f} committees/s)"),
        Line2D([], [], color=BLUE, marker="o", linestyle="none", markersize=3.2, label="planner")],
        loc="upper left", fontsize=4.9, handletextpad=0.3, borderaxespad=0.2)'''
assert s.count(old_head) == 1
s = s.replace(old_head, new_head)
for a, b in [('a.set_title("(a) Against the true optimum, 10–26 agents", loc="left", pad=4)',
              'a.set_title("(b) Against the true optimum, 10–26 agents", loc="left", pad=4)'),
             ('b.set_title("(b) Tasks served at scale", loc="left", pad=4)',
              'b.set_title("(c) Tasks served at scale", loc="left", pad=4)'),
             ('which = sys.argv[2:] or ["time", "optimum", "e2_cost", "e2_time", "edge"]',
              'which = sys.argv[2:] or ["planner_time", "time", "optimum", "e2_cost", "e2_time", "edge"]')]:
    assert s.count(a) == 1, a
    s = s.replace(a, b)
open(p, "w").write(s)
print("patched")
