"""One-off edit of report_figs.py: readable size ticks in Figures 2(a) and 3(c), Figure 3's titles and overflow note."""
P = "/path/to/bft_mas/.claude/worktrees/flow-report/artifacts/flowreport/report_figs.py"
s = open(P).read()
pairs = [
("""    label_ends(a, ends, gap=0.17, log=True)
    log_ticks(a, "x", sizes)
""", """    label_ends(a, ends, gap=0.17, log=True)
    log_ticks(a, "x", [100, 200, 300, 500, 1000])
"""),
("""            a.text(i, TOP - 0.004, f"↑ {len(over)} more,\\nup to {over[-1]:.2f}", fontsize=5.2, color=INK2, ha="center",
                   va="top")
""", """            a.text(i - 0.32, TOP - 0.004, f"{len(over)} more above,\\nup to {over[-1]:.2f} ↗", fontsize=5.2, color=INK2,
                   ha="right", va="top")
"""),
("""    a.set_title("(b) Against the true optimum, 10–26 agents", loc="left", pad=4)
""", """    a.set_title("(b) Against the optimum, 10–26 agents", loc="left", pad=4)
"""),
("""    b.set_xscale("log")
    log_ticks(b, "x", sizes)
    b.set_xlim(85, 3600)
""", """    b.set_xscale("log")
    log_ticks(b, "x", [100, 200, 300, 500, 1000])
    b.set_xlim(85, 3600)
"""),
]
for a, b in pairs:
    assert s.count(a) == 1, a[:70]
    s = s.replace(a, b)
open(P, "w").write(s)
print("patched")
