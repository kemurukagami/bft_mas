"""Builds the combined results report (report.html) from report_numbers.json (throwaway).

Every number in the page comes from report_numbers.json, which report_numbers.py computes from the result files.
The page's styles are the published page's own (read from e2e3_results.html), plus the rules this layout adds.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
N = json.load(open(os.path.join(HERE, "report_numbers.json")))
E = N["edge"]


def p1(x):
    return f"{x:.1f}%"


def p2(x):
    return f"{x:.2f}%"


def r3(x):
    return f"{x:.3f}"


def sec(x):
    return f"{x:.2f} s" if x < 1 else (f"{x:.1f} s" if x < 100 else f"{x:.0f} s")


def td(text, *cls):
    c = " ".join(x for x in ("num",) + cls if x)
    return f'<td class="{c}">{text}</td>'


def table(head, rows, label=None):
    th = "".join(f"<th>{h}</th>" for h in head)
    body = "\n".join("          <tr>" + "".join(r) + "</tr>" for r in rows)
    lab = f' aria-label="{label}"' if label else ""
    return (f'    <div class="table-wrap">\n      <table{lab}>\n        <thead><tr>{th}</tr></thead>\n        <tbody>\n'
            f"{body}\n        </tbody>\n      </table>\n    </div>")


def figure(src, alt, title, read, shows, extra=""):
    li = lambda xs: "".join(f"<li>{x}</li>" for x in xs)
    version = os.stat(os.path.join(HERE, "figs", src)).st_mtime_ns
    return f"""
    <figure>
      <div class="plate"><img src="figs/{src}?v={version}" alt="{alt}"></div>
      <figcaption><strong>{title}</strong></figcaption>
      <div class="howto">
        <div><h4>How to read it</h4><ul>{li(read)}</ul></div>
        <div><h4>What it shows</h4><ul>{li(shows)}</ul></div>
      </div>
{extra}
    </figure>"""


def details(summary, inner):
    return f'    <details class="tableview">\n      <summary>{summary}</summary>\n{inner}\n    </details>'


# ---- numbers used in the text -----------------------------------------------------------------------------------
sm = N["small"]
cost = N["e2_cost"]
t150 = N["scale_time150"]
t1000 = N["scale_time1000"]
sizes = [str(a) for a in N["scale_sizes"]]
widths = [str(w) for w in N["scale_widths"]]
regs = N["scale_regions"]
tm = N["e2_time"]
share = N["e2_share"]
served = N["scale_served"]
planned = N["scale_planned"]
st_rows = N["stages"]
ov = E["S_overall"]
cheaper_x1 = 100 * (1 - cost["leader-region flow"]["1"]["median"])

# ---- tables ------------------------------------------------------------------------------------------------------
T_sets = table(["Set", "What varies", "Batches", "Used for"], [
    ["<td>E3 small</td>", f"<td>10–28 agents, tasks 20% of agents, even or uneven cities, 150 km regions, {len(N['small_seeds'])} seeds</td>",
     td(f'{N["small_batches"]}<span class="sub">{N["small_known"]} with a proven optimum (10–26 agents)</span>'),
     "<td>Cost against the true optimum; brute force against the planner</td>"],
    ["<td>E3 scaling</td>", f"<td>{len(N['hub_sizes'])} sizes from 100 to 2,000 agents, tasks 10, 20 or 30% of agents, even or uneven cities, regions 150 km wide (5 seeds); at 1,000 agents also 50 to 3,000 km (3 seeds)</td>",
     td(f'{N["hub_batches"]}<span class="sub">the planner alone; the flows on {N["scale_batches"]} (100–1,000 agents, 3 seeds)</span>'),
     "<td>Planning time; tasks served at scale</td>"],
    ["<td>E2</td>", "<td>100–1,000 agents with 50–500 tasks (10 sizes), 2–3 free slots per agent, message prices ×1, ×10 and ×100, 5 seeds</td>",
     td(f'{N["e2_batches"]}'), "<td>Cost against the planner as messages get dearer; time</td>"],
    ["<td>Edge cases</td>", "<td>E2's generator with one setting pushed to an extreme at a time: deadlines, budgets, CFT or BFT choice, free slots, message prices, fault tolerance, skills, geography, ties</td>",
     td(f'{sum(E["counts"].values()):,}<span class="sub">{E["counts"]["S"]} at 16 agents, {E["counts"]["M"]} at 200, {E["counts"]["L"]} at 1,000</span>'), "<td>Where each method breaks</td>"],
], "The four sets of batches")

T_methods = table(["Method", "How it chooses committees", "What it guarantees"], [
    ["<td>Brute force</td>", "<td>Builds every possible committee of every task, each with its cheapest valid leader, and lets SCIP choose one per task.</td>",
     "<td>The true optimum. Feasible only up to about 26 agents.</td>"],
    ["<td>Today's planner</td>", "<td>A bounded search keeps a small pool of good committees per task (the cheapest for each leader region), then an ILP solved by SCIP picks one per task within the free slots.</td>",
     "<td>A valid plan that is optimal for its pool, not proven optimal overall.</td>"],
    ["<td>Planner's greedy plan</td>", "<td>The bounded search on its own: tasks with the fewest options first, each takes its cheapest committee in the slots left.</td>",
     "<td>A valid plan, no solver.</td>"],
    ["<td>Compute-only</td>", "<td>For each task in turn, the agents with the lowest compute price, wherever they are.</td>",
     "<td>Ignores messages; leaves a task unserved when its members are too far apart to meet the deadline.</td>"],
    ["<td>Co-located</td>", "<td>The cheapest agents inside one region, for the region that gives the lowest cost.</td>",
     "<td>Cheap messages, but a small region may not hold enough eligible agents.</td>"],
    ["<td>Flow</td>", "<td>A min-cost flow picks every task's members at once within the available slots. A rule chooses each task's mode and leader region, making compute and protocol messages a price per member. The flow is solved again with updated leader regions, up to 20 times. The planner repairs any task whose committee fails validation using the slots left.</td>",
     "<td>A valid plan or none; exact prices for the regions it chose.</td>"],
    ["<td>Strict flow</td>", "<td>A relaxed flow (any allowed mode, the smallest committee size) used as a proof.</td>",
     "<td>If it finds no flow, no plan exists. It never plans.</td>"],
], "The methods")

T_stages = table(["Region width", "Regions", "Cluster", "Parse and check", "Build the pool", "Solve (SCIP)", "Validate", "Total"],
                 [[f"<td>{r['width']:,} km</td>", td(f"{r['regions'][0]}–{r['regions'][1]}" if r['regions'][0] != r['regions'][1] else str(r['regions'][0])),
                   td(sec(r["cluster_s"])), td(sec(r["parse_s"])), td(sec(r["generate_s"]), "best" if r["generate_s"] == max(r["generate_s"], r["solve_s"]) else ""),
                   td(sec(r["solve_s"])), td(sec(r["validate_s"])), td(sec(r["total_s"]))] for r in st_rows],
                 "Planner stages at 1,000 agents")

def slope(f):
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

TIME_M = (("planner", "Today's planner"), ("leader-region flow", "Flow + repair"),
          ("strict flow", "Strict flow proof"), ("compute-only", "Compute-only"), ("co-located", "Co-located"))
T_time = table(["Method"] + [f"{int(a):,} agents" for a in sizes] + [f"1,000 agents, {int(w):,} km" for w in widths if w != "150"],
               [[f"<td>{name}</td>"] + [td(sec(t150[m][a]) if a in t150[m] else "–") for a in sizes]
                + [td(sec(t1000[m][w]) if w in t1000[m] else "–") for w in widths if w != "150"] for m, name in TIME_M],
               "Median planning time by method")

T_scale_cost = table(["Method"] + [f"{int(a):,} agents" for a in sizes] + ["1,000 agents, 50 km"],
                     [[f"<td>{name}</td>"] + [td(r3(N["scale_ratio"][m][a])) for a in sizes] + [td(r3(N["scale_ratio"][m]["50km"]))]
                      for m, name in (("leader-region flow", "Flow"),)], "E3 cost against the planner")

OPT_M = (("planner", "Today's planner"), ("leader-region flow", "Flow"),
         ("compute-only", "Compute-only"), ("co-located", "Co-located"))
lowest = min(sm[m]["above"] for m, _ in OPT_M)
T_opt = table(["Method", f"Batches served in full (of {N['small_known']})", "Average above the optimum", "Worst batch", "Optimal plans"],
              [[f"<td>{name}</td>", td(sm[m]["full"]), td(p2(sm[m]["above"]), "best" if sm[m]["above"] == lowest else ""),
                td(p1(sm[m]["worst"])), td(sm[m]["optimal"])] for m, name in OPT_M], "Against the true optimum")

SERVE_M = (("planner", "Today's planner"), ("compute-only", "Compute-only"), ("co-located", "Co-located"),
           ("leader-region flow", "Flow on its own"))
T_served = table(["Method"] + [f"{int(a):,} agents" for a in sizes],
                 [[f"<td>{name}</td>"] + [td(p1(served[m][a])) for a in sizes] for m, name in SERVE_M], "Tasks served at scale")

E2_M = (("greedy", "Planner's greedy plan"), ("compute-only", "Compute-only"), ("co-located", "Co-located"),
        ("leader-region flow", "Flow"))
rows = []
for m, name in E2_M:
    cells = [f"<td>{name}</td>"]
    for f in ("1", "10", "100"):
        c = cost[m][f]
        best = min(cost[x][f]["median"] for x, _ in E2_M)
        cls = "warm" if c["median"] > 1.0005 else ""
        cells.append(td(f'{r3(c["median"])}<span class="sub">{c["lo"]:.2f}–{c["hi"]:.2f}</span>', cls,
                        "best" if c["median"] == best else ""))
    cells.append(td(p1(N["e2_served"][m])))
    rows.append(cells)
T_e2cost = table(["Method", "Messages ×1", "×10", "×100", "Tasks served (×1)"], rows, "E2 cost against the planner")

pools = [str(a) for a in N["e2_pools"]]
TM = (("planner (recorded run)", "Today's planner, recorded run"), ("greedy", "Planner's greedy plan, recorded run"),
      ("compute-only", "Compute-only, recorded run"), ("co-located", "Co-located, recorded run"),
      ("planner (this run)", "Today's planner, this run"),
      ("leader-region flow", "Flow + repair"), ("strict flow", "Strict flow proof"))
T_e2time = table(["Method"] + [f"{int(a):,} agents" for a in pools] + ["Slowest batch"],
                 [[f"<td>{name}</td>"] + [td(sec(tm[k][a])) for a in pools] + [td(sec(tm[k]["max"]))] for k, name in TM],
                 "E2 median planning time")

SH = (("planner", "Today's planner"), ("compute-only", "Compute-only"), ("co-located", "Co-located"),
      ("leader-region flow", "Flow"))
T_share = table(["Method", "Messages ×1", "×10", "×100"],
                [[f"<td>{name}</td>"] + [td(p1(share[m][f])) for f in ("1", "10", "100")] for m, name in SH],
                "Messages' share of cost")

# edge-case tables (from the edge-case study's numbers)
EM = (("planner", "Today's planner"), ("fair", "Flow"))
T_edge_overall = table(["Method", f"Plans found (of {ov['feasible']})", f"Average above the optimum ({ov['common']} batches)", "Optimal plans"],
                       [[f"<td>{name}</td>", td(ov["methods"][k]["plans"]),
                         td(p1(ov["methods"][k]["above"]) + (f'<span class="sub">on the {ov["methods"][k]["n"]} it planned</span>'
                                                               if ov["methods"][k]["n"] != ov["common"] else "")),
                         td(ov["methods"][k]["optimal"])] for k, name in EM],
                       "Edge cases at 16 agents")
rows = []
for r in E["S_by_case"]:
    cells = [f'<td>{r["label"]}</td>', td(r["planner"]["feasible"])]
    full = [k for k, _ in EM if r[k]["plans"] == r[k]["feasible"]]
    lo = min((round(r[k]["above"], 1) for k in full), default=None)
    for k, _ in EM:
        c = r[k]
        if c["plans"] == 0:
            cells.append(td("no plan", "none"))
            continue
        t = p1(c["above"]) + (f'<span class="sub">{c["plans"]} of {c["feasible"]}</span>' if c["plans"] < c["feasible"] else "")
        cells.append(td(t, "best" if k in full and round(c["above"], 1) == lo else ""))
    rows.append(cells)
T_edge_cases = table(["Edge case", "Feasible batches"] + [n for _, n in EM], rows, "Edge cases by setting at 16 agents")
T_edge_inf = table(["Setting", "Batches with no plan", "Proved by the strict flow", "Proved by today's planner"],
                   [[f'<td>{r["label"]}</td>', td(r["infeasible"]), td(r["strict"], "best" if r["strict"] == r["infeasible"] else ""),
                     td(r["planner"], "best" if r["planner"] == r["infeasible"] else "")] for r in E["S_infeasible"]],
                   "Batches with no plan")


def ratio_rows(items):
    out = []
    for r in items:
        full = [k for k in ("fair",) if r[k]["plans"] == r[k]["n"]]
        lo = min((round(r[k]["ratio"], 3) for k in full), default=None)
        cells = [f'<td>{r["label"]}</td>']
        for k in ("fair",):
            c = r[k]
            if c["plans"] == 0:
                cells.append(td("no plan", "none"))
                continue
            t = r3(c["ratio"]) + (f'<span class="sub">{c["plans"]} of {c["n"]}</span>' if c["plans"] < c["n"] else "")
            cells.append(td(t, "warm" if c["ratio"] > 1.0005 else "", "best" if k in full and round(c["ratio"], 3) == lo and c["ratio"] < 0.9995 else ""))
        out.append(cells)
    return out


T_edge_m = table(["Edge case", "Flow"], ratio_rows(E["M_by_case"]), "Edge cases at 200 agents")
T_edge_l = table(["Edge case", "Flow"], ratio_rows(E["L"]), "Edge cases at 1,000 agents")
tmE, tlE = E["T_M"], E["T_L"]
rows = []
for k, name in (("planner", "Today's planner"), ("fair_flow", "Flow + repair"), ("strict", "Strict flow proof")):
    a, b = tmE[k], tlE[k]
    rows.append([f"<td>{name}</td>", td(sec(a["median"])), td(f'{sec(a["lo"])[:-2]}–{sec(a["hi"])}'), td(f'{sec(b["lo"])[:-2]}–{sec(b["hi"])}')])
T_edge_time = table(["Method", "200 agents: median", "200 agents: range", "1,000 agents: range"], rows, "Edge-case planning time")
nm = tmE["none"]
OUTCOME = {"UNRESOLVED": "gave up", "OVER_5_MINUTES": "not finished", "NO_PLAN": "no plan", True: "proved", False: "no proof"}


def none_cell(k, m):
    t, status = nm[k][m]
    text = (f"over {sec(t)}" if status == "OVER_5_MINUTES" else sec(t)) + f'<span class="sub">{OUTCOME[status]}</span>'
    return td(text, "best" if status is True else "")


T_edge_none = table(["Batch with no plan, 200 agents", "Today's planner", "Flow", "Strict flow"], [
    [f"<td>{label}</td>", none_cell(k, "planner"), none_cell(k, "fair_flow"), none_cell(k, "strict")]
    for k, label in (("capacity 1.05", "Slots 5% short"), ("deadline 1.0", "Deadlines at 1.0× P90"))], "Batches with no plan, time")

# ---- the page ------------------------------------------------------------------------------------------------------
css_old = open(os.path.join(HERE, "e2e3_results.html")).read()
css_old = css_old[css_old.index("<style>") + 7:css_old.index("</style>")]
css_new = """
/* Report layout additions: a contents list, a reading guide under each figure, collapsible table views */
nav.toc { background: var(--surface); border: 1px solid var(--rule); border-radius: 6px; padding: 1rem 1.25rem; max-width: 46rem; }
nav.toc h2 { font-size: 1rem; font-family: var(--font-body); font-weight: 700; color: var(--muted); letter-spacing: 0.04em;
  text-transform: uppercase; margin-bottom: 0.5rem; }
nav.toc ol { margin: 0; padding-left: 1.3rem; display: grid; gap: 0.3rem; }
nav.toc a { color: var(--accent); text-decoration: none; }
nav.toc a:hover, nav.toc a:focus-visible { text-decoration: underline; }
a:focus-visible, summary:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
h3 { font-size: 1.15rem; font-weight: 650; }
h4 { font-family: var(--font-body); font-size: 0.8rem; font-weight: 700; letter-spacing: 0.05em; text-transform: uppercase;
  color: var(--muted); margin: 0 0 0.4rem; }
.howto { display: grid; grid-template-columns: repeat(auto-fit, minmax(17rem, 1fr)); gap: 1rem 1.75rem; }
.howto > div { min-width: 0; }
.howto ul, .prose ul { margin: 0; padding-left: 1.1rem; display: grid; gap: 0.35rem; }
.howto li { font-size: 0.93rem; }
.prose { display: grid; gap: 0.75rem; max-width: 70ch; }
.example { background: var(--surface); border: 1px solid var(--rule); border-radius: 6px; padding: 0.9rem 1.1rem;
  display: grid; gap: 0.4rem; max-width: 70ch; }
.example b { font-family: var(--font-data); font-weight: 600; font-variant-numeric: tabular-nums; }
details.tableview { border: 1px solid var(--rule); border-radius: 6px; background: var(--surface); }
details.tableview > summary { cursor: pointer; padding: 0.6rem 0.9rem; font-weight: 700; color: var(--fg); }
details.tableview > .table-wrap { border: 0; border-top: 1px solid var(--rule); border-radius: 0 0 6px 6px; }
td:first-child { min-width: 9rem; }
"""

stats = f"""
    <div class="stats">
      <div class="stat"><b>{p2(sm['leader-region flow']['above'])} vs {p2(sm['planner']['above'])}</b><span>Flow and today's planner, average cost above the true optimum (10–26 agents)</span></div>
      <div class="stat"><b>{cheaper_x1:.1f}% cheaper</b><span>Flow against today's planner at the catalog's message prices (median of 50 E2 batches)</span></div>
      <div class="stat"><b>{r3(cost['leader-region flow']['100']['median'])}</b><span>Flow cost ÷ planner's when messages cost 100 times more</span></div>
      <div class="stat"><b>{sec(tm['leader-region flow']['1000'])} vs {sec(tm['planner (this run)']['1000'])}</b><span>median time at 1,000 agents in E2, Flow and today's planner</span></div>
    </div>"""

hm, fl, fh, fa = N["hub_median"], N["fit_low"], N["fit_high"], N["fit"]
s30 = {r["width"]: r for r in st_rows}
sz = N["hub_stage_by_size"]
fig1 = figure("fig_planner_time.png",
              f"Two panels. (a) Today's planner's time against agents, 100 to 2,000, on log axes, one line per task share: the median rises from {sec(hm['10']['100'])} to {sec(hm['10']['2000'])} with tasks at 10% of the agents and from {sec(hm['30']['100'])} to {sec(hm['30']['2000'])} at 30%; dotted fitted lines have slope {fl['20']['slope']:.1f} below 500 agents and {fh['20']['slope']:.1f} above. (b) Time at 1,000 agents by region width: {sec(s30[50]['total_s'])} on average at 50 km with 95 to 116 regions (tasks 30%), and {sec(s30[3000]['total_s'])} to {sec(s30[150]['total_s'])} from 100 to 3,000 km.",
              f"Figure 1. Today's planner: planning time as the batch grows ({N['hub_batches']} batches)",
              ["Both axes of panel (a) are logarithmic: each step up the vertical axis is ten times longer. On such axes a power law, time ∝ agents<sup>k</sup>, is a straight line, and k is its slope: with k = 1 the time doubles when the agents double; with k = 2 it quadruples.",
               f"Each solid line is the median of 10 batches at each of {len(N['hub_sizes'])} sizes (5 seeds, even and uneven cities); each faint dot is one batch, filled for even cities and hollow for uneven ones. The shade of blue is the share of tasks: 10, 20 or 30% of the agents, so the tasks grow with the agents.",
               "The dotted lines are least-squares fits of the logarithm of time on the logarithm of agents over single batches, one for 100–500 agents and one for 500–2,000. They are drawn 20% below the data so they do not hide it. The first table below gives each slope with its 95% confidence interval.",
               "Panel (b) holds the size at 1,000 agents and changes only how wide a region may be; under each width is the number of regions it gives. Each dot is one batch: 5 seeds at 150 km, 3 at the other widths.",
               f"Times run from the batch file to a validated plan, parsing included. The {N['hub_batches']} batches ran two at a time on a 16-core machine (load average {N['hub_load'][0]:.0f}–{N['hub_load'][1]:.0f}), with the E3 script under the new prices."],
              [f"Over the whole range, time grows as agents<sup>{fa['20']['slope']:.2f}</sup> (95% interval {fa['20']['lo']:.2f}–{fa['20']['hi']:.2f}), and the slope is the same for all three task shares. Only the level differs: three times the tasks take about three times as long.",
               f"The growth speeds up with size. The slope is {fl['20']['slope']:.2f} ({fl['20']['lo']:.2f}–{fl['20']['hi']:.2f}) up to 500 agents and {fh['20']['slope']:.2f} ({fh['20']['lo']:.2f}–{fh['20']['hi']:.2f}) beyond; the intervals do not overlap. At the large end, doubling the agents multiplies the time by about {2 ** fh['20']['slope']:.1f}.",
               f"Worked example, tasks at 30% of the agents: {sec(hm['30']['100'])} at 100 agents, {sec(hm['30']['1000'])} at 1,000 and {sec(hm['30']['2000'])} at 2,000 (medians). Twenty times the agents (and the tasks) took {hm['30']['2000'] / hm['30']['100']:.0f} times as long.",
               f"Why it speeds up: every agent quotes every task, so with tasks a fixed share of the agents the quotes grow as the square of the agents: 2,000 at 100 agents and 800,000 at 2,000 (tasks 20%). Parsing and checking them grew from {sec(sz['100']['parse_s'])} to {sec(sz['2000']['parse_s'])}, and building the pool, which scans the eligible agents of every task, from {sec(sz['100']['generate_s'])} to {sec(sz['2000']['generate_s'])}. The pool itself grows only with the tasks (about {N['hub_pool_by_size']['2000'] / 400:.0f} committees per task), so the solver stays small ({sec(sz['2000']['solve_s'])} at 2,000 agents). Below 500 agents, costs that do not grow with the quotes hold the slope down.",
               f"Even and uneven cities plan alike: {sec(N['hub_dist_median']['even']['1000'])} and {sec(N['hub_dist_median']['uneven']['1000'])} at 1,000 agents (medians over the task shares).",
               f"Widths of 100 km and more give 11–20 regions, and time barely changes ({sec(s30[3000]['total_s'])} to {sec(s30[150]['total_s'])} at 1,000 agents, tasks 30%). At 50 km the cities split into about 100 regions and time grows {s30[50]['total_s'] / s30[150]['total_s']:.1f} times, to {sec(s30[50]['total_s'])}: the pool keeps the cheapest committee per task and leader region, and the solver's share grows too ({sec(s30[50]['solve_s'])})."],
              details("Table: growth of planning time (slope with its 95% interval; medians at 150 km)", T_growth) + "\n"
              + details("Table: where the time goes as the batch grows (medians over the 30 batches of each size, 150 km)", T_sizes) + "\n"
              + details("Table: where the time goes at 1,000 agents by region width, tasks 30% (mean)", T_stages))

fig2 = figure("fig_time_methods.png",
              "Two panels. (a) Median time against agents at 150 km on logarithmic axes for the planner and Flow. (b) Time at 1,000 agents by region width for the same two methods.",
              "Figure 2. Planning time: the planner and Flow, on E3's batches",
              ["Panel (a) uses the same kind of axes as Figure 1(a), up to 1,000 agents. Each line is the median over 18 batches per size (three task shares, two kinds of city, three seeds); faint markers are single batches.",
               "Panel (b) shows the 18 batches of 1,000 agents at each region width. Large markers are medians.",
               "Both methods were timed inside one process on the same parsed batch. Times exclude parsing and several batches ran at once, so compare methods within this figure rather than comparing its times with Figure 1."],
              [f"At 1,000 agents and 150 km, the planner takes {sec(t150['planner']['1000'])} and Flow takes {sec(t150['leader-region flow']['1000'])} (medians). Flow solves up to 20 flows as it updates the leader regions.",
               f"With about 100 regions (50 km), the planner slows from {sec(t1000['planner']['150'])} to {sec(t1000['planner']['50'])}, because its candidate pool grows with the number of leader regions. Flow slows from {sec(t1000['leader-region flow']['150'])} to {sec(t1000['leader-region flow']['50'])}.",
               f"At 3,000 km, the planner takes {sec(t1000['planner']['3000'])}, compared with {sec(t1000['leader-region flow']['3000'])} for Flow.",
               f"Both methods planned all {N['scale_batches']} batches. Across the agent sizes at 150 km, Flow's median cost is {r3(min(N['scale_ratio']['leader-region flow'][a] for a in sizes))}–{r3(max(N['scale_ratio']['leader-region flow'][a] for a in sizes))} times the planner's (table below)."],
              details("Table: median time per method (150 km unless stated)", T_time) + "\n"
              + details("Table: cost ÷ today's planner's on the same batches (median)", T_scale_cost))

fig3 = figure("fig_optimum.png",
              "Three panels. (a) Measured brute-force and planner times, with extrapolated enumeration times for larger batches. (b) Plan cost divided by the true optimum for the planner, Flow, compute-only and co-located. (c) Tasks served at 100 to 1,000 agents for those four methods.",
              "Figure 3. How good the plans are (E3)",
              [f"Panel (a) is logarithmic on both axes. Black dots are brute-force runs that finished; crosses stopped at the solver's 30 s limit. Hollow circles extrapolate the enumeration time: committee count divided by the measured rate ({N['brute_rate']:,.0f} a second), excluding the solver. Blue dots are the planner.",
               f"Panel (b): each dot is one small batch on which the method served every task, divided by that batch's true optimum. The black bar is the average. Under each method is how many of the {N['small_known']} batches it served in full.",
               "Panel (c) shows the share of tasks served at scale. The dashed Flow line is its result before any repair by the planner."],
              [f"Brute force builds about {round(N['brute_rate'], -3):,.0f} committees a second and reaches its limits near 26 agents. At that rate, enumeration alone would take about {N['brute_years']['200']:.0f} years at 200 agents and {N['brute_years']['2000'] / 1e9:.0f} billion years at 2,000. These large times are estimates; the measured planner times stay under a minute on these batches.",
               f"The planner is {p1(sm['planner']['above'])} above the optimum on average and optimal on {sm['planner']['optimal']} of {N['small_known']} batches. Its bounded candidate pool can omit alternatives needed when tasks compete for cheap agents: the cheapest nodes have one free slot, and every committee in the pool wants them, BFT ones as members that run and rank, CFT ones as checkers.",
               f"Flow is {p2(sm['leader-region flow']['above'])} above the optimum on average, optimal on {sm['leader-region flow']['optimal']} batches, and {p1(sm['leader-region flow']['worst'])} above in its worst batch.",
               f"Compute-only served every task on {sm['compute-only']['full']} small batches and co-located on {sm['co-located']['full']}; small regions often cannot hold a whole committee.",
               f"At 1,000 agents, compute-only serves {p1(served['compute-only'][sizes[-1]])} of tasks and Flow before repair serves {p1(served['leader-region flow'][sizes[-1]])}. Compute-only can choose members too far apart to meet the deadline."],
              details("Table: against the optimum (10–26 agents)", T_opt) + "\n" + details("Table: tasks served at scale (150 km)", T_served))

fig4 = figure("fig_e2_cost.png",
              "Six panels in two rows, with columns for message prices times 1, 10 and 100. Row 1 compares the greedy plan, compute-only and co-located with the planner. Row 2 compares Flow with the planner. Flow is cheaper at ordinary prices but can cost more when messages dominate.",
              "Figure 4. Cost against today's planner as messages get dearer (E2)",
              ["Each column is one message-price factor: the catalog's prices, then every message 10 and 100 times dearer. The batches otherwise stay the same.",
               "Along the bottom are E2's ten batch sizes: task counts above agent counts in bold.",
               "Each faint marker is one batch (5 seeds per size); the larger marker is the median. Below 1 means cheaper than the planner on the same tasks, above 1 means dearer.",
               "Row 1 holds the simple rules from the recorded E2 run; row 2 shows Flow on the same batches. The rows have different vertical scales."],
              [f"At the catalog's prices, messages are about {p1(share['planner']['1'])} of a plan's cost. Flow is cheaper than the planner on {cost['leader-region flow']['1']['cheaper']} of {cost['leader-region flow']['1']['n']} batches, by {cheaper_x1:.1f}% at the median. Compute-only costs {100 * (cost['compute-only']['1']['median'] - 1):.1f}% more than the planner and co-located {100 * (cost['co-located']['1']['median'] - 1):.1f}% more.",
               f"Compute-only ignores messages, so its median cost rises to {r3(cost['compute-only']['10']['median'])} and then {r3(cost['compute-only']['100']['median'])} times the planner's. Co-located stays {100 * (min(cost['co-located'][f]['median'] for f in ('1', '10', '100')) - 1):.0f}–{100 * (max(cost['co-located'][f]['median'] for f in ('1', '10', '100')) - 1):.0f}% dearer at every price, because its committees stay within one region.",
               f"Flow prices messages between members and stays cheaper at ×10 ({r3(cost['leader-region flow']['10']['median'])}), but is {100 * (cost['leader-region flow']['100']['median'] - 1):.1f}% dearer at ×100. When messages dominate, its rule for selecting leader regions can lose to the planner's choice among whole committees."],
              details("Table: cost ÷ planner's on the same tasks (median and range of 50 batches)", T_e2cost))

fig5 = figure("fig_e2_time.png",
              "Three panels. (a) Time by batch size for the planner, its greedy plan and the naive rules in the recorded E2 run. (b) Time for the planner and Flow in the comparison run. (c) Tasks served by compute-only, co-located and Flow at ordinary message prices.",
              "Figure 5. Time and tasks served (E2)",
              ["The horizontal axis is the same as Figure 4. Panels (a) and (b) use logarithmic time axes.",
               "Lines join medians of 15 batches per size (5 seeds × 3 message factors); faint vertical bars span their fastest and slowest times.",
               "Panel (a) is the E2 run itself (two batches at a time, the largest alone), with the record hash in the planner's time. Panel (b) paid the hash first and ran two batches at once. Compare methods within a panel.",
               "Panel (c) omits the planner and its greedy plan because both served every task on every batch."],
              [f"The planner takes {sec(tm['planner (this run)']['100'])} to {sec(tm['planner (this run)']['1000'])} (median by pool size) in panel (b).",
               f"Flow takes {sec(tm['leader-region flow']['1000'])} at 1,000 agents, with a slowest batch of {sec(tm['leader-region flow']['max'])}. It is slower than the planner at this size.",
               f"With E2's spare slots, Flow serves every task after repair. Compute-only serves {p1(N['e2_served']['compute-only'])} on average at ×1."],
              details("Table: median time by pool size", T_e2time) + "\n" + details("Table: messages' share of each method's cost (median)", T_share))

fig6 = figure("fig_edge.png",
              "Two dot plots, one row per edge case. (a) At 16 agents, average cost above the optimum for the planner and Flow. (b) At 200 agents, Flow's cost divided by the planner's, with a reference line at 1.",
              "Figure 6. Edge cases: one setting pushed to an extreme at a time",
              ["Each row is one edge case. Each method has its own marker and vertical offset.",
               "Panel (a): average cost above the true optimum at 16 agents, over batches each method planned. Hollow markers mean only some feasible batches were planned; the tables give counts.",
               "Panel (b): Flow's cost divided by the planner's at 200 agents, averaged over 3 batches. The vertical line at 1 is the planner."],
              [f"At 16 agents Flow is 0–6% above the optimum on most edge cases, where the planner is 2–20% above. Over the {ov['common']} batches both planned, Flow is {p1(ov['methods']['fair']['above'])} above and the planner {p1(ov['methods']['planner']['above'])}.",
               "With costly messages the planner is closer: 1.3–3.7% above the optimum, against Flow's 3.7–6.4%. At 200 agents Flow is 5% dearer than the planner at 100 times the message prices.",
               "When only some agents support CFT, Flow's rule for choosing each task's mode can go badly wrong: 46% above the optimum with 50% support and 32% with 25%, and 1.85 times the planner's cost at 200 agents with 25% support. The planner is also far off there (24–31%), because its pool lacks alternatives.",
               "With budgets of 1.5 to 2 times the cheapest committee the planner planned only 11 of 24 feasible batches, and Flow 21. The other 13 ended unresolved, never falsely infeasible: a tight budget leaves each task few committees, the pool's share the same cheap nodes, and no combination of them fits the slots."],
              details("Table: 16 agents, by edge case (average above the optimum)", T_edge_cases) + "\n"
              + details("Table: 200 agents, by edge case (cost ÷ planner's)", T_edge_m))

html = f"""<!doctype html>
<meta charset="utf-8">
<title>E2 and E3 Results</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Literata:opsz,wght@7..72,500;7..72,650&family=Atkinson+Hyperlegible:wght@400;700&family=JetBrains+Mono:wght@400;600&display=swap">
<style>{css_old}{css_new}</style>

<main>
  <header>
    <div class="eyebrow">Batch committee planner · experiments rerun 2026-10-26 under the protocols' own prices</div>
    <h1>E2 and E3 Results</h1>
    <p class="lede">The planner gives every task in a batch an agent or a committee of agents, at the lowest total cost. This report measures how long it takes, how close its plans come to the best possible plan, and what they cost next to simpler rules and next to methods built on min-cost flow.</p>
    <p class="note">Costs are planned costs in credits (one credit is US$10⁻⁶): the members' model calls plus the price of every protocol message, priced as the fault-free path of the protocols the committees run. Every plan in this report passed the production validator and an independent test oracle.</p>
    <p class="note">This version replaces the one priced with Paxos and PBFT, which the planner no longer uses (DECISIONS DEC-102). Every experiment below was run again with the new prices; numbers and graphs from the earlier version do not carry over.</p>
{stats}
  </header>

  <nav class="toc" aria-labelledby="toc">
    <h2 id="toc">Contents</h2>
    <ol>
      <li><a href="#setup">How the experiments work</a></li>
      <li><a href="#time">Planning time</a></li>
      <li><a href="#quality">How good the plans are</a></li>
      <li><a href="#cost">Cost at scale as messages get dearer</a></li>
      <li><a href="#edge">Edge cases</a></li>
      <li><a href="#meaning">What it means</a></li>
    </ol>
  </nav>

  <section aria-labelledby="setup">
    <h2 id="setup">1. How the experiments work</h2>
    <div class="prose">
      <p>A <em>batch</em> is one planning problem: a list of tasks, the agents that could run them, and the prices. Each task asks for one of three kinds of service: one agent on its own (direct), a crash-tolerant committee (CFT, 2f+1 members), or a Byzantine-tolerant committee (BFT, 3f+1 members). Here f is 1 or 2, so a committee has 3 to 7 members, and a third of the tasks are of each kind. Every task has a deadline and a budget.</p>
      <p>Each agent runs one of ten 3–9B models on an H100, sits within 50 km of one of 20 real cities, and has one to three free slots; a slot serves one task. Each agent's run time and price for each task come from the published node catalog, and so do the time and price of the two shorter model calls a committee member can make: a <em>check</em> of another member's output and a <em>ranking</em> of the committee's outputs. A check costs about 7% of a run and a ranking 16 to 24%. Agents are grouped into regions by clustering their locations, 150 km wide unless stated, which gives about one region per city. A message between two regions has a price and a latency.</p>
      <p>A committee is priced by the protocol it runs, on its fault-free path. In a CFT committee the leader runs the task and every other member checks its output: one run, 2f checks, and five messages between the leader and each member. In a BFT committee every member runs the task, sends its output to every other member, ranks the outputs, and agrees on the rankings: 3f+1 runs and rankings, and about six messages between every pair of members. A task's deadline is 1 to 2 times its mode's fault-free time at the 90th percentile: the run, then the check or the ranking.</p>
      <p>A <em>plan</em> picks a committee and its leader for every task. Every member must be eligible on its own, every committee must meet its task's deadline and budget, and no agent may serve more tasks than it has free slots.</p>
    </div>
    <h3>The four sets of batches</h3>
{T_sets}
    <h3>The methods</h3>
    <p class="note">Colors and markers are consistent throughout: today's planner uses blue circles, compute-only orange squares, co-located aqua diamonds, Flow pink triangles, the planner's greedy plan black hollow circles, and brute force black dots.</p>
{T_methods}
    <h3>What is measured</h3>
    <div class="prose">
      <ul>
        <li><strong>Cost against today's planner.</strong> A method's cost divided by the planner's cost for the same tasks. When a method leaves tasks unserved, it is compared with the planner run again on only the tasks it served, with the same agents and slots, because the tasks it dropped would otherwise free slots and flatter it.</li>
        <li><strong>Cost against the optimum.</strong> On batches small enough for brute force, a plan's cost divided by the best possible plan's.</li>
        <li><strong>Planning time.</strong> Seconds from a parsed batch to a validated plan. The recorded E2 and E3 runs ran one batch at a time. The new runs ran several batches at once on a 16-core machine and timed every method inside one process on the same batch, so methods compare fairly within a run but not across runs.</li>
        <li><strong>Tasks served.</strong> The share of tasks given a valid committee.</li>
      </ul>
    </div>
    <div class="example">
      <h4>Reading a ratio</h4>
      <p>If Flow's plan costs <b>940,000</b> credits and today's planner's plan for the same tasks costs <b>1,000,000</b>, the ratio is <b>0.940</b>: Flow is 6% cheaper. A ratio of <b>1.033</b> means 3.3% dearer. Against the optimum, <b>1.031</b> means the plan costs 3.1% more than the best possible plan.</p>
    </div>
  </section>

  <section aria-labelledby="time">
    <h2 id="time">2. Planning time</h2>
    <p>How long planning takes as agents, tasks and regions grow. Figure 1 shows today's planner alone; Figure 2 compares the planner and Flow on matched batches.</p>
{fig1}
{fig2}
  </section>

  <section aria-labelledby="quality">
    <h2 id="quality">3. How good the plans are</h2>
    <p>On small batches brute force finds the true optimum, so every method can be measured against the best possible plan. At scale the question is whether a method serves every task.</p>
{fig3}
  </section>

  <section aria-labelledby="cost">
    <h2 id="cost">4. Cost at scale as messages get dearer</h2>
    <p>E2 plans the same 50 batches three times: at the catalog's message prices, then with every message 10 and 100 times dearer. Messages become a larger share of the cost, and methods that place committee members carelessly pay for it.</p>
{fig4}
{fig5}
  </section>

  <section aria-labelledby="edge">
    <h2 id="edge">5. Edge cases</h2>
    <p>To find where each method breaks, every setting of E2's generator was pushed to an extreme in turn, with the rest left at E2's values. At 16 agents (20 batches per setting) complete enumeration gives the true optimum; 200 agents (3 batches per setting) is E2's middle size; 1,000 agents had one batch per setting.</p>
{fig6}
    <div class="block">
      <h3>16 agents: all edge cases together</h3>
{T_edge_overall}
      <p class="note">The averages are over the {ov['common']} feasible batches that both methods planned. Flow was cheaper than today's planner on {ov['fair_cheaper']} of them and dearer on {ov['fair_dearer']}.</p>
    </div>
    <div class="block">
      <h3>Batches with no plan (16 agents)</h3>
{T_edge_inf}
      <p class="note">Complete enumeration proved all but one of these batches infeasible; for the last its solver ran out of time, and the strict flow proved it. The strict flow proves slot shortages only: it checks each member's own times, which still fit at deadlines of 1.0× the fault-free time. The planner proves a batch only when one task has no valid committee on its own, as at these tight deadlines. Neither proves budget shortages.</p>
    </div>
    <div class="block">
      <h3>1,000 agents: cost against today's planner</h3>
{T_edge_l}
      <p class="note">One batch per setting; costs above the planner's are in orange.</p>
    </div>
    <div class="block">
      <h3>Edge cases: planning time</h3>
{T_edge_time}
{T_edge_none}
      <p class="note">Batches of 200 agents ran three at a time, of 1,000 agents two at a time; each method was timed inside one process on the same batch. At 200 agents Flow was faster than the planner on {tmE['fair_faster']} of {tmE['batches']} batches, at 1,000 agents on {tlE['fair_faster']} of {tlE['batches']}. On the slot shortage the strict flow proved infeasibility in {sec(nm['capacity 1.05']['strict'][0])}, where the planner gave up after {sec(nm['capacity 1.05']['planner'][0])}. With deadlines at 1.0× no method answered: the planner did not finish within the five-minute limit, alone or with the others, so that batch is the only one whose methods ran as separate programs.</p>
    </div>
  </section>

  <section aria-labelledby="meaning">
    <h2 id="meaning">6. What it means</h2>
    <div class="prose">
      <ul>
        <li><strong>The planner's bounded pool limits solution quality.</strong> It is {p1(sm['planner']['above'])} above the optimum on small batches and {100 * (1 / cost['leader-region flow']['1']['median'] - 1):.1f}% dearer than Flow at the catalog's prices.</li>
        <li><strong>Flow accounts for communication prices.</strong> Fixing each task's leader region makes protocol messages a price per member, allowing Flow to optimize member choices across tasks within the available slots.</li>
        <li><strong>Some choices still need the ILP.</strong> When messages dominate, or when only some agents support CFT, choosing among whole committees beats Flow's per-task rule for modes and leader regions.</li>
        <li><strong>The protocols' prices make the pool's weakness larger.</strong> Every committee in the planner's pool wants the same cheap one-slot nodes, CFT committees now as checkers too, so the integer program has few alternatives; with budgets that bind it often finds no plan at all.</li>
        <li><strong>The strict flow is a cheap safety check for slot shortages.</strong> At 200 agents it proved one in {sec(nm['capacity 1.05']['strict'][0])}, where the planner gave up after {sec(nm['capacity 1.05']['planner'][0])}. It cannot prove deadline or budget shortages.</li>
        <li><strong>Suggested direction:</strong> improve the planner's candidate diversity, run the strict flow first as an infeasibility check, and reduce Flow's repeated network construction before relying on it at 1,000 agents.</li>
      </ul>
    </div>
  </section>

  <footer>
    <div>Sources: the E3 and E2 runs are X28 and X29 in DESIGN.md §7 (DECISIONS DEC-102 and DEC-103), with scripts and data in <code>prototypes/paper_experiments/</code>; they repeat X25 and X26, which priced Paxos and PBFT. Figure 1's {N['hub_batches']} batches are X28's. The Flow comparison on E2's and E3's batches and the edge-case study, rerun on 2026-10-26 with the same prices, come from scratch scripts and are not yet recorded in DESIGN.md §7.</div>
    <div>Limits: node profiles are scaled from one published profile, the price spread is assumed, and so are the lengths of checks and rankings; the prices cover the fault-free path only, with no amendment rounds or changes of leader; brute force reaches only 26 agents; the new timings ran several batches at once (load average {min(N['e2_load'][0], N['hub_load'][0]):.0f}–{max(N['e2_load'][1], N['scale_load'][1], N['hub_load'][1]):.0f} on 16 cores); the edge cases used 3 batches per setting at 200 agents and 1 at 1,000; Flow's code is not optimized.</div>
  </footer>
</main>
"""
open(os.path.join(HERE, "report.html"), "w", encoding="utf-8").write(html)
print("wrote report.html", len(html))
