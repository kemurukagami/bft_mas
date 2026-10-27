"""One-off edit of report_figs.py: Figure 3 spacing, ticks and legend."""
P = "/path/to/bft_mas/.claude/worktrees/flow-report/artifacts/flowreport/report_figs.py"
s = open(P).read()
pairs = [
("""    fig, (z, a, b) = plt.subplots(1, 3, figsize=(7.6, 2.8), gridspec_kw={"wspace": 0.4, "width_ratios": [0.85, 1.45, 0.9]})
""", """    fig, (z, a, b) = plt.subplots(1, 3, figsize=(7.8, 2.8), gridspec_kw={"wspace": 0.5, "width_ratios": [0.85, 1.45, 0.9]})
"""),
("""               label=f"brute force, lower bound ({rate:,.0f}/s)"),
""", """               label="brute force, lower bound"),
"""),
("""    b.set_xscale("log")
    log_ticks(b, "x", [100, 200, 300, 500, 1000])
    b.set_xlim(85, 3600)
""", """    b.set_xscale("log")
    log_ticks(b, "x", [100, 300, 1000])
    b.set_xlim(85, 3600)
"""),
]
for a, b in pairs:
    assert s.count(a) == 1, a[:70]
    s = s.replace(a, b)
open(P, "w").write(s)
print("patched")
