"""One-off edit of report_figs.py: Figure 1 from the 510 new planner runs (results/e3t/), with fitted growth exponents."""
P = "/path/to/bft_mas/.claude/worktrees/flow-report/artifacts/flowreport/report_figs.py"
s = open(P).read()


def sub(a, b):
    global s
    assert s.count(a) == 1, a[:80]
    s = s.replace(a, b)


sub('''E3_HUBS = "/path/to/bft_mas/prototypes/paper_experiments/results/e3_hubs.csv"
''', '''E3_HUBS = os.path.join(HERE, "results/e3t/*.csv")     # the planner alone on 510 batches (e3_scaling.py, unchanged)
''')

sub('''def figure_planner_time(out):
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
''', '''T975 = 1.959964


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
    for share, color in SHARE.items():
        pts = [r for r in w150 if r["task_percent"] == share]
        for dist in DIST:
            mine = [r for r in pts if r["distribution"] == dist]
            off = {10: 0.95, 20: 1.0, 30: 1.05}[share] * (0.985 if dist == "even" else 1.015)
            a.scatter([r["agents"] * off for r in mine], [r["total_s"] for r in mine], s=5, linewidth=0.5, alpha=0.55,
                      zorder=2, facecolor=color if dist == "even" else "white", edgecolor=color)
        med = [st.median(r["total_s"] for r in pts if r["agents"] == x) for x in sizes]
        a.plot(sizes, med, color=color, linewidth=1.3, marker="o", markersize=2.6, zorder=3)
        f = fit([(r["agents"], r["total_s"]) for r in pts])
        ends = [sizes[0], sizes[-1]]
        a.plot(ends, [10 ** (f["intercept"] + f["slope"] * math.log10(x)) for x in ends], color=INK2, linewidth=0.8,
               linestyle=(0, (1, 1.6)), zorder=4)
        hs.append(Line2D([], [], color=color, marker="o", markersize=3,
                         label=f"tasks {share}% of agents: exponent {f['slope']:.2f} ({f['lo']:.2f}–{f['hi']:.2f})"))
    hs.append(Line2D([], [], color=INK2, linewidth=0.8, linestyle=(0, (1, 1.6)), label="fitted power law"))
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
    a.legend(handles=hs, loc="upper left", fontsize=5.3, handlelength=1.8, borderaxespad=0.3, labelspacing=0.35)
''')

sub('''    b.set_yscale("log")
    log_ticks(b, "y", [2, 5, 10, 20, 50])
    b.set_ylim(2, 80)
''', '''    b.set_yscale("log")
    log_ticks(b, "y", [1, 2, 5, 10, 20, 50, 100])
    b.set_ylim(min(r["total_s"] for r in big) / 1.25, max(r["total_s"] for r in big) * 1.3)
''')

sub('''        labels.append(f"{w:,} km\\n{min(reg)}–{max(reg)} regions" if min(reg) != max(reg) else f"{w:,} km\\n{min(reg)} regions")
    b.set_xticks(range(len(widths)))
    b.set_xticklabels(labels, fontsize=6)
''', '''        labels.append(f"{w:,} km\\n{min(reg)}–{max(reg)}" if min(reg) != max(reg) else f"{w:,} km\\n{min(reg)}")
    b.set_xticks(range(len(widths)))
    b.set_xticklabels(labels, fontsize=5.6)
''')

sub('''    b.set_xlabel("region width limit")
    b.set_title(f"(b) {max(sizes):,} agents, by region width", loc="left", pad=4)
    b.legend(handles=[''', '''    b.set_xlabel("region width limit (and regions it gives)")
    b.set_title("(b) 1,000 agents, by region width", loc="left", pad=4)
    b.legend(handles=[''')

# Figure 2 (b): every width the flows ran at
sub('''    widths = [w for w in ("50", "150", "1000", "3000") if any(r["width_km"] == w for r in pts)]
''', '''    widths = sorted({r["width_km"] for r in pts}, key=int)
''')
sub('''    b.set_xticklabels([f"{int(w):,} km\\n" + (f"{regions[w][0]}–{regions[w][1]}" if regions[w][0] != regions[w][1] else f"{regions[w][0]}") + " regions" for w in widths], fontsize=6.2)
    b.grid(axis="x", visible=False)
    b.set_xlabel("region width limit")
''', '''    b.set_xticklabels([f"{int(w):,} km\\n" + (f"{regions[w][0]}–{regions[w][1]}" if regions[w][0] != regions[w][1] else f"{regions[w][0]}") for w in widths], fontsize=5.6)
    b.grid(axis="x", visible=False)
    b.set_xlabel("region width limit (and regions it gives)")
''')
open(P, "w").write(s)
print("patched")
