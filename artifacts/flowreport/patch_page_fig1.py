"""One-off edit of report_page.py: Figure 1 on the 510 new planner batches with fitted growth, and every caption
that the new data change (sets table, Figure 2's axes, Figure 3's numbers, footer)."""
P = "/path/to/bft_mas/.claude/worktrees/flow-report/artifacts/flowreport/report_page.py"
s = open(P).read()


def sub(a, b):
    global s
    assert s.count(a) == 1, a[:90]
    s = s.replace(a, b)


# ---- the sets table ------------------------------------------------------------------------------------------------
sub('''    ["<td>E3 small</td>", "<td>10–28 agents, tasks 20% of agents, even or uneven cities, 150 km regions, 3 seeds</td>",
     td(f'{N["small_batches"]}<span class="sub">{N["small_known"]} with a proven optimum</span>'),''',
    '''    ["<td>E3 small</td>", f"<td>10–28 agents, tasks 20% of agents, even or uneven cities, 150 km regions, {len(N['small_seeds'])} seeds</td>",
     td(f'{N["small_batches"]}<span class="sub">{N["small_known"]} with a proven optimum (10–26 agents)</span>'),''')
sub('''    ["<td>E3 scaling</td>", "<td>100–1,000 agents, tasks 10, 20 or 30% of agents, even or uneven cities, regions 50–3,000 km wide, 3 seeds</td>",
     td(f'{N["hub_batches"]}<span class="sub">flows on {N["scale_batches"]}</span>'),''',
    '''    ["<td>E3 scaling</td>", f"<td>{len(N['hub_sizes'])} sizes from 100 to 2,000 agents, tasks 10, 20 or 30% of agents, even or uneven cities, regions 150 km wide (5 seeds); at 1,000 agents also 50 to 3,000 km (3 seeds)</td>",
     td(f'{N["hub_batches"]}<span class="sub">the planner alone; the flows on {N["scale_batches"]} (100–1,000 agents, 3 seeds)</span>'),''')

# ---- growth tables ---------------------------------------------------------------------------------------------------
sub('''TIME_M = (("planner", "Today's planner"),''', '''def slope(f):
    return f'{f["slope"]:.2f}<span class="sub">{f["lo"]:.2f}–{f["hi"]:.2f}</span>'


T_growth = table(["Tasks", "100–2,000 agents", "100–500 agents", "500–2,000 agents", "Median at 100 agents", "At 1,000", "At 2,000"],
                 [[f"<td>{k}% of agents</td>", td(slope(N["fit"][k])), td(slope(N["fit_low"][k])), td(slope(N["fit_high"][k])),
                   td(sec(N["hub_median"][k]["100"])), td(sec(N["hub_median"][k]["1000"])), td(sec(N["hub_median"][k]["2000"]))]
                  for k in ("10", "20", "30")], "Growth of planning time")
SZ = ("100", "200", "500", "1000", "1500", "2000")
T_sizes = table(["Stage"] + [f"{int(a):,} agents" for a in SZ],
                [[f"<td>{name}</td>"] + [td(sec(N["hub_stage_by_size"][a][k])) for a in SZ]
                 for k, name in (("cluster_s", "Cluster into regions"), ("parse_s", "Parse and check"), ("generate_s", "Build the pool"),
                                 ("solve_s", "Solve (SCIP)"), ("validate_s", "Validate"), ("total_s", "Total"))]
                + [["<td>Committees in the pool</td>"] + [td(f'{N["hub_pool_by_size"][a]:,.0f}') for a in SZ]],
                "Planner stages by batch size")

TIME_M = (("planner", "Today's planner"),''')

# ---- Figure 1 --------------------------------------------------------------------------------------------------------
start = s.index('fig1 = figure("fig_planner_time.png",')
end = s.index('fig2 = figure("fig_time_methods.png",')
s = s[:start] + '''hm, fl, fh, fa = N["hub_median"], N["fit_low"], N["fit_high"], N["fit"]
s30 = {r["width"]: r for r in st_rows}
sz = N["hub_stage_by_size"]
fig1 = figure("fig_planner_time.png",
              f"Two panels. (a) Today's planner's time against agents, 100 to 2,000, on log axes, one line per task share: the median rises from {sec(hm['10']['100'])} to {sec(hm['10']['2000'])} with tasks at 10% of the agents and from {sec(hm['30']['100'])} to {sec(hm['30']['2000'])} at 30%; dotted fitted lines have slope 1.3 below 500 agents and 1.7 above. (b) Time at 1,000 agents by region width: {sec(s30[50]['total_s'])} on average at 50 km with 95 to 116 regions (tasks 30%), and {sec(s30[3000]['total_s'])} to {sec(s30[150]['total_s'])} from 100 to 3,000 km.",
              f"Figure 1. Today's planner: planning time as the batch grows ({N['hub_batches']} batches)",
              ["Both axes of panel (a) are logarithmic: each step up the vertical axis is ten times longer. On such axes a power law, time ∝ agents<sup>k</sup>, is a straight line, and k is its slope: with k = 1 the time doubles when the agents double; with k = 2 it quadruples.",
               f"Each solid line is the median of 10 batches at each of {len(N['hub_sizes'])} sizes (5 seeds, even and uneven cities); each faint dot is one batch, filled for even cities and hollow for uneven ones. The shade of blue is the share of tasks: 10, 20 or 30% of the agents, so the tasks grow with the agents.",
               "The dotted lines are least-squares fits of the logarithm of time on the logarithm of agents over single batches, one for 100–500 agents and one for 500–2,000. They are drawn 20% below the data so they do not hide it. The first table below gives each slope with its 95% confidence interval.",
               "Panel (b) holds the size at 1,000 agents and changes only how wide a region may be; under each width is the number of regions it gives. Each dot is one batch: 5 seeds at 150 km, 3 at the other widths.",
               f"Times run from the batch file to a validated plan, parsing included. The {N['hub_batches']} batches ran two at a time on a 16-core machine (load average {N['hub_load'][0]:.0f}–{N['hub_load'][1]:.0f}), with the recorded E3 script unchanged."],
              [f"Over the whole range, time grows as agents<sup>{fa['20']['slope']:.2f}</sup> (95% interval {fa['20']['lo']:.2f}–{fa['20']['hi']:.2f}), and the slope is the same for all three task shares. Only the level differs: three times the tasks take about three times as long.",
               f"The growth speeds up with size. The slope is {fl['20']['slope']:.2f} ({fl['20']['lo']:.2f}–{fl['20']['hi']:.2f}) up to 500 agents and {fh['20']['slope']:.2f} ({fh['20']['lo']:.2f}–{fh['20']['hi']:.2f}) beyond; the intervals do not overlap. At the large end, doubling the agents multiplies the time by about {2 ** fh['20']['slope']:.1f}.",
               f"Worked example, tasks at 30% of the agents: {sec(hm['30']['100'])} at 100 agents, {sec(hm['30']['1000'])} at 1,000 and {sec(hm['30']['2000'])} at 2,000 (medians). Twenty times the agents (and the tasks) took {hm['30']['2000'] / hm['30']['100']:.0f} times as long.",
               f"Why it speeds up: every agent quotes every task, so with tasks a fixed share of the agents the quotes grow as the square of the agents: 2,000 at 100 agents and 800,000 at 2,000 (tasks 20%). Parsing and checking them grew from {sec(sz['100']['parse_s'])} to {sec(sz['2000']['parse_s'])}, and building the pool, which scans the eligible agents of every task, from {sec(sz['100']['generate_s'])} to {sec(sz['2000']['generate_s'])}. The pool itself grows only with the agents, so the solver stays small ({sec(sz['2000']['solve_s'])} at 2,000 agents). Below 500 agents, costs that do not grow with the quotes hold the slope down.",
               f"Even and uneven cities plan alike: {sec(N['hub_dist_median']['even']['1000'])} and {sec(N['hub_dist_median']['uneven']['1000'])} at 1,000 agents (medians over the task shares).",
               f"Widths of 100 km and more give 11–20 regions, and time barely changes ({sec(s30[3000]['total_s'])} to {sec(s30[150]['total_s'])} at 1,000 agents, tasks 30%). At 50 km the cities split into about 100 regions and time grows {s30[50]['total_s'] / s30[150]['total_s']:.1f} times, to {sec(s30[50]['total_s'])}: the pool keeps the cheapest committee per task and leader region, and the solver's share grows too ({sec(s30[50]['solve_s'])})."],
              details("Table: growth of planning time (slope with its 95% interval; medians at 150 km)", T_growth) + "\\n"
              + details("Table: where the time goes as the batch grows (medians over the 30 batches of each size, 150 km)", T_sizes) + "\\n"
              + details("Table: where the time goes at 1,000 agents by region width, tasks 30% (mean)", T_stages))

''' + s[end:]

# ---- Figure 2's first reading note ---------------------------------------------------------------------------------
sub('''["Panel (a) uses the same axes as Figure 1(a). Each line is the median over 18 batches per size''',
    '''["Panel (a) uses the same kind of axes as Figure 1(a), up to 1,000 agents, where all four methods ran. Each line is the median over 18 batches per size''')

# ---- Figure 3: numbers from the data ----------------------------------------------------------------------------------
start = s.index('fig3 = figure("fig_optimum.png",')
line_end = s.index("\n", start + len('fig3 = figure("fig_optimum.png",') + 1)
alt_line = s[start + len('fig3 = figure("fig_optimum.png",') + 1:line_end]
assert alt_line.strip().startswith('"Three panels.')
new_alt = ('''              f"Three panels. (a) Brute force time against the number of possible committees, log axes, rising to the 30 second solver limit near a hundred thousand committees and to billions of years beyond, while the planner stays under a minute. (b) Plan cost divided by the optimum for six methods, worst batch: the planner {1 + sm['planner']['worst'] / 100:.2f}, the first flow {1 + sm['first flow']['worst'] / 100:.2f}, the leader-region flow {1 + sm['leader-region flow']['worst'] / 100:.2f}, the seeded ILP {1 + sm['seeded ILP']['worst'] / 100:.2f}, compute-only {1 + sm['compute-only']['worst'] / 100:.2f}, co-located {1 + sm['co-located']['worst'] / 100:.2f}. (c) Tasks served at 100 to 1,000 agents: the planner and the leader-region flow on its own at 100 percent, the first flow on its own {min(served['first flow'].values()):.0f} to {max(served['first flow'].values()):.0f} percent, co-located {served['co-located']['100']:.0f} percent at 100 agents rising to nearly 100, compute-only {min(served['compute-only'].values()):.0f} to {max(served['compute-only'].values()):.0f} percent.",''')
s = s[:start + len('fig3 = figure("fig_optimum.png",') + 1] + new_alt + s[line_end:]
sub('''hollow circles are a lower bound for larger batches, from the rate at which brute force builds committees.''',
    '''hollow circles are a lower bound for larger batches: their committees divided by the rate at which brute force builds them ({N['brute_rate']:,.0f} a second).''')
sub('''["Panel (a) is logarithmic on both axes. Black dots''', '''[f"Panel (a) is logarithmic on both axes. Black dots''')
sub('''["Brute force builds about 10,000 committees a second. It stops near 26 agents; at 200 agents just building the committees would take decades. The planner stays under a minute everywhere.",''',
    '''[f"Brute force builds about {N['brute_rate']:,.0f} committees a second. It stops near 26 agents; just building the committees would take about {N['brute_years']['200']:.0f} years at 200 agents and {N['brute_years']['2000'] / 1e9:.0f} billion years at 2,000. The planner stays under a minute everywhere.",''')

# ---- footer ------------------------------------------------------------------------------------------------------------
sub('''the new timings ran several batches at once (load average {N['e2_load'][0]:.0f}–{max(N['e2_load'][1], N['scale_load'][1]):.0f} on 16 cores);''',
    '''the new timings ran several batches at once (load average {min(N['e2_load'][0], N['hub_load'][0]):.0f}–{max(N['e2_load'][1], N['scale_load'][1], N['hub_load'][1]):.0f} on 16 cores);''')
sub('''The flow-based methods on E2's and E3's batches (run 2026-10-26)''',
    '''Figure 1's {N['hub_batches']} batches (run 2026-10-26) are today's planner run by the recorded E3 script, unchanged, on more sizes, seeds and widths. The flow-based methods on E2's and E3's batches (run 2026-10-26)''')
open(P, "w").write(s)
print("patched")
