"""One-off edit of report_figs.py: Figure 1's growth fitted below and above 500 agents; shorter width labels."""
P = "/path/to/bft_mas/.claude/worktrees/flow-report/artifacts/flowreport/report_figs.py"
s = open(P).read()
pairs = [
("""        f = fit([(r["agents"], r["total_s"]) for r in pts])
        ends = [sizes[0], sizes[-1]]
        a.plot(ends, [10 ** (f["intercept"] + f["slope"] * math.log10(x)) for x in ends], color=INK2, linewidth=0.8,
               linestyle=(0, (1, 1.6)), zorder=4)
        hs.append(Line2D([], [], color=color, marker="o", markersize=3,
                         label=f"tasks {share}% of agents: exponent {f['slope']:.2f} ({f['lo']:.2f}–{f['hi']:.2f})"))
    hs.append(Line2D([], [], color=INK2, linewidth=0.8, linestyle=(0, (1, 1.6)), label="fitted power law"))
""", """        for lo, hi in ((sizes[0], 500), (500, sizes[-1])):         # the growth rate below and above 500 agents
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
"""),
("""    a.legend(handles=hs, loc="upper left", fontsize=5.3, handlelength=1.8, borderaxespad=0.3, labelspacing=0.35)
""", """    a.legend(handles=hs, loc="upper left", fontsize=5.6, handlelength=1.8, borderaxespad=0.3, labelspacing=0.35)
"""),
("""    log_ticks(b, "y", [1, 2, 5, 10, 20, 50, 100])
    b.set_ylim(min(r["total_s"] for r in big) / 1.25, max(r["total_s"] for r in big) * 1.3)
""", """    log_ticks(b, "y", [2, 3, 5, 10, 20, 50])
    b.set_ylim(2, max(r["total_s"] for r in big) * 1.3)
"""),
("""        labels.append(f"{w:,} km\\n{min(reg)}–{max(reg)}" if min(reg) != max(reg) else f"{w:,} km\\n{min(reg)}")
    b.set_xticks(range(len(widths)))
    b.set_xticklabels(labels, fontsize=5.6)
""", """        labels.append(f"{w:,}\\n{min(reg)}–{max(reg)}" if min(reg) != max(reg) else f"{w:,}\\n{min(reg)}")
    b.set_xticks(range(len(widths)))
    b.set_xticklabels(labels, fontsize=5.8)
"""),
("""    b.set_xlabel("region width limit (and regions it gives)")
    b.set_title("(b) 1,000 agents, by region width", loc="left", pad=4)
    b.legend(handles=[""", """    b.set_xlabel("region width limit, km (and the regions it gives)")
    b.set_title("(b) 1,000 agents, by region width", loc="left", pad=4)
    b.legend(handles=["""),
("""    b.set_xticklabels([f"{int(w):,} km\\n" + (f"{regions[w][0]}–{regions[w][1]}" if regions[w][0] != regions[w][1] else f"{regions[w][0]}") for w in widths], fontsize=5.6)
    b.grid(axis="x", visible=False)
    b.set_xlabel("region width limit (and regions it gives)")
""", """    b.set_xticklabels([f"{int(w):,}\\n" + (f"{regions[w][0]}–{regions[w][1]}" if regions[w][0] != regions[w][1] else f"{regions[w][0]}") for w in widths], fontsize=5.8)
    b.grid(axis="x", visible=False)
    b.set_xlabel("region width limit, km (and the regions it gives)")
"""),
]
for a, b in pairs:
    assert s.count(a) == 1, a[:70]
    s = s.replace(a, b)
open(P, "w").write(s)
print("patched")
