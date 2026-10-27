"""report_page.py for the reruns under the average-case cost model (DEC-102, DEC-103), part A: the parts that do
not depend on the new numbers. Keeps the user's simplified presentation (DEC-101); removes the column-generation
bound, which was not rerun (DEC-103)."""
import os

P = os.path.join(os.path.dirname(os.path.abspath(__file__)), "report_page.py")
s = open(P).read()


def sub(a, b):
    global s
    assert s.count(a) == 1, a[:90]
    s = s.replace(a, b)


sub('''    ["<td>Edge cases</td>", "<td>E2's generator with one setting pushed to an extreme at a time: deadlines, budgets, CFT or BFT choice, free slots, message prices, fault tolerance, skills, geography, ties</td>",
     td('1,068<span class="sub">920 at 16 agents, 138 at 200, 10 at 1,000</span>'), "<td>Where each method breaks</td>"],''',
    '''    ["<td>Edge cases</td>", "<td>E2's generator with one setting pushed to an extreme at a time: deadlines, budgets, CFT or BFT choice, free slots, message prices, fault tolerance, skills, geography, ties</td>",
     td(f'{sum(E["counts"].values()):,}<span class="sub">{E["counts"]["S"]} at 16 agents, {E["counts"]["M"]} at 200, {E["counts"]["L"]} at 1,000</span>'), "<td>Where each method breaks</td>"],''')
sub('''    ["<td>Strict flow</td>", "<td>A relaxed flow (any allowed mode, the smallest committee size) used as a proof.</td>",
     "<td>If it finds no flow, no plan exists. It never plans.</td>"],
    ["<td>Column generation</td>", "<td>A lower bound on the optimum for batches too large for brute force (edge cases only).</td>",
     "<td>A floor no plan can beat. Takes minutes.</td>"],''',
    '''    ["<td>Strict flow</td>", "<td>A relaxed flow (any allowed mode, the smallest committee size) used as a proof.</td>",
     "<td>If it finds no flow, no plan exists. It never plans.</td>"],''')
sub('''rows = []
for r in E["M_bound"]:
    vals = [r[k] for k in ("planner", "fair", "colgen")]
    lo = min(round(v, 1) for v in vals)
    rows.append([f'<td>{r["label"]}</td>'] + [td(p1(v), "best" if round(v, 1) == lo else "") for v in vals])
T_edge_bound = table(["Message prices", "Today's planner", "Flow", "Column generation"], rows,
                     "Against a lower bound")
''', '')
sub('''    <div class="block">
      <h3>200 agents: against a lower bound</h3>
{T_edge_bound}
      <p class="note">Percent above a column-generation lower bound on the optimum, one batch per setting. On the {E['M_bound_other']['n']} other settings where column generation converged, today's planner was {E['M_bound_other']['planner'][0]:.1f}–{E['M_bound_other']['planner'][1]:.1f}% above the bound and Flow {E['M_bound_other']['fair'][0]:.2f}–{E['M_bound_other']['fair'][1]:.2f}%.</p>
    </div>
''', '')
sub('''    <div class="eyebrow">Batch committee planner · experiments run 2026-10-23 to 2026-10-26</div>''',
    '''    <div class="eyebrow">Batch committee planner · experiments rerun 2026-10-26 under the protocols' own prices</div>''')
sub('''    <p class="note">Costs are planned costs in credits (one credit is US$10⁻⁶): compute plus the price of every protocol message. Every plan in this report passed the production validator and an independent test oracle.</p>''',
    '''    <p class="note">Costs are planned costs in credits (one credit is US$10⁻⁶): the members' model calls plus the price of every protocol message, priced as the fault-free path of the protocols the committees run. Every plan in this report passed the production validator and an independent test oracle.</p>
    <p class="note">This version replaces the one priced with Paxos and PBFT, which the planner no longer uses (DECISIONS DEC-102). Every experiment below was run again with the new prices; numbers and graphs from the earlier version do not carry over.</p>''')
sub('''      <p>Each agent runs one of ten 3–9B models on an H100, sits within 50 km of one of 20 real cities, and has one to three free slots; a slot serves one task. Each agent's run time and compute price for each task come from the published node catalog. Agents are grouped into regions by clustering their locations, 150 km wide unless stated, which gives about one region per city. A message between two regions has a price and a latency.</p>''',
    '''      <p>Each agent runs one of ten 3–9B models on an H100, sits within 50 km of one of 20 real cities, and has one to three free slots; a slot serves one task. Each agent's run time and price for each task come from the published node catalog, and so do the time and price of the two shorter model calls a committee member can make: a <em>check</em> of another member's output and a <em>ranking</em> of the committee's outputs. A check costs about 7% of a run and a ranking 16 to 24%. Agents are grouped into regions by clustering their locations, 150 km wide unless stated, which gives about one region per city. A message between two regions has a price and a latency.</p>
      <p>A committee is priced by the protocol it runs, on its fault-free path. In a CFT committee the leader runs the task and every other member checks its output: one run, 2f checks, and five messages between the leader and each member. In a BFT committee every member runs the task, sends its output to every other member, ranks the outputs, and agrees on the rankings: 3f+1 runs and rankings, and about six messages between every pair of members. A task's deadline is 1 to 2 times its mode's fault-free time at the 90th percentile: the run, then the check or the ranking.</p>''')
sub('''               f"Times run from the batch file to a validated plan, parsing included. The {N['hub_batches']} batches ran two at a time on a 16-core machine (load average {N['hub_load'][0]:.0f}–{N['hub_load'][1]:.0f}), with the recorded E3 script unchanged."],''',
    '''               f"Times run from the batch file to a validated plan, parsing included. The {N['hub_batches']} batches ran two at a time on a 16-core machine (load average {N['hub_load'][0]:.0f}–{N['hub_load'][1]:.0f}), with the E3 script under the new prices."],''')
sub('''              f"Two panels. (a) Today's planner's time against agents, 100 to 2,000, on log axes, one line per task share: the median rises from {sec(hm['10']['100'])} to {sec(hm['10']['2000'])} with tasks at 10% of the agents and from {sec(hm['30']['100'])} to {sec(hm['30']['2000'])} at 30%; dotted fitted lines have slope 1.3 below 500 agents and 1.7 above.''',
    '''              f"Two panels. (a) Today's planner's time against agents, 100 to 2,000, on log axes, one line per task share: the median rises from {sec(hm['10']['100'])} to {sec(hm['10']['2000'])} with tasks at 10% of the agents and from {sec(hm['30']['100'])} to {sec(hm['30']['2000'])} at 30%; dotted fitted lines have slope {fl['20']['slope']:.1f} below 500 agents and {fh['20']['slope']:.1f} above.''')
# fig1 uses fl and fh before they are defined in the original order? They are defined just above fig1: check.
assert s.index('hm, fl, fh, fa = N["hub_median"], N["fit_low"], N["fit_high"], N["fit"]') < s.index("fig1 = figure(")
sub('''    <div>Sources: the recorded E3 and E2 runs are X25 and X26 in DESIGN.md §7 (DECISIONS DEC-94 and DEC-95), with scripts and data in <code>prototypes/paper_experiments/</code>. Figure 1's {N['hub_batches']} batches (run 2026-10-26) are today's planner run by the recorded E3 script on more sizes, seeds and widths. The Flow comparison on E2's and E3's batches (run 2026-10-26) and the edge-case study (run 2026-10-25) come from scratch scripts and are not yet recorded in DESIGN.md §7.</div>''',
    '''    <div>Sources: the E3 and E2 runs are X28 and X29 in DESIGN.md §7 (DECISIONS DEC-102 and DEC-103), with scripts and data in <code>prototypes/paper_experiments/</code>; they repeat X25 and X26, which priced Paxos and PBFT. Figure 1's {N['hub_batches']} batches are X28's. The Flow comparison on E2's and E3's batches and the edge-case study, rerun on 2026-10-26 with the same prices, come from scratch scripts and are not yet recorded in DESIGN.md §7.</div>''')
sub('''    <div>Limits: node profiles are scaled from one published profile and the price spread is assumed; brute force reaches only 26 agents;''',
    '''    <div>Limits: node profiles are scaled from one published profile, the price spread is assumed, and so are the lengths of checks and rankings; the prices cover the fault-free path only, with no amendment rounds or changes of leader; brute force reaches only 26 agents;''')
open(P, "w").write(s)
print("patched report_page.py, part A")
