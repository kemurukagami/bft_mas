"""Point the report's scripts at the reruns under the average-case cost model (DECISIONS DEC-102, DEC-103)."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def patch(name, pairs):
    p = os.path.join(HERE, name)
    s = open(p).read()
    for a, b in pairs:
        assert s.count(a) == 1, (name, a)
        s = s.replace(a, b)
    open(p, "w").write(s)
    print("patched", name)


patch("report_figs.py", [
    ('''HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, "/path/to/bft_mas/prototypes/paper_experiments")''',
     '''HERE = os.path.dirname(os.path.abspath(__file__))
# Data: the reruns under the average-case cost model (DECISIONS DEC-102, DEC-103), X28 and X29 and the flows on them.
DATA = os.path.join(HERE, "results/avg")
PE = "/path/to/bft_mas/.claude/worktrees/flow-report/prototypes/paper_experiments"
sys.path.insert(0, PE)'''),
    ('''E2_REC = "/path/to/bft_mas/prototypes/paper_experiments/results/e2_plans.csv"''',
     '''E2_REC = os.path.join(PE, "results/avg_e2_plans.csv")'''),
    ('''E3_HUBS = os.path.join(HERE, "results/e3t/*.csv")     # the planner alone on 510 batches (e3_scaling.py, unchanged)
E3_BRUTE = "/path/to/bft_mas/prototypes/paper_experiments/results/e3_brute.csv"''',
     '''E3_HUBS = os.path.join(DATA, "e3t/*.csv")     # the planner alone on 510 batches (e3_scaling.py)
E3_BRUTE = os.path.join(PE, "results/avg_e3_brute.csv")'''),
    ('''    rows = read(os.path.join(HERE, "results/e3/scale_*.csv"))
    for r in rows:
        r["method"] = RULE.get(r["method"], r["method"])
    methods = ("planner", "leader-region flow")''',
     '''    rows = read(os.path.join(DATA, "e3/scale_*.csv"))
    for r in rows:
        r["method"] = RULE.get(r["method"], r["method"])
    methods = ("planner", "leader-region flow")'''),
    ('''    small = read(os.path.join(HERE, "results/e3/small_*.csv"))''',
     '''    small = read(os.path.join(DATA, "e3/small_*.csv"))'''),
    ('''    rows = [r for r in read(os.path.join(HERE, "results/e3/scale_*.csv")) if r["width_km"] == "150"]''',
     '''    rows = [r for r in read(os.path.join(DATA, "e3/scale_*.csv")) if r["width_km"] == "150"]'''),
    ('''    new = [r for r in read(os.path.join(HERE, "results/e2/*.csv"))]''',
     '''    new = [r for r in read(os.path.join(DATA, "e2/*.csv"))]'''),
    ('''    d = json.load(open(os.path.join(HERE, "page_tables.json")))''',
     '''    d = json.load(open(os.path.join(HERE, "page_tables_avg.json")))'''),
])
patch("report_numbers.py", [
    ('''small = F.read(os.path.join(HERE, "results/e3/small_*.csv"))''', '''small = F.read(os.path.join(F.DATA, "e3/small_*.csv"))'''),
    ('''for m in ("planner", "first flow", "leader-region flow", "seeded ILP", "compute-only", "co-located"):
    mine = [r for r in small if r["method"] == m and key(r) in optimum]''',
     '''for m in ("planner", "leader-region flow", "compute-only", "co-located"):
    mine = [r for r in small if r["method"] == m and key(r) in optimum]'''),
    ('''                            for m in ("planner", "first flow", "leader-region flow", "seeded ILP")}''',
     '''                            for m in ("planner", "leader-region flow")}'''),
    ('''scale = F.read(os.path.join(HERE, "results/e3/scale_*.csv"))''', '''scale = F.read(os.path.join(F.DATA, "e3/scale_*.csv"))'''),
    ('''METHODS = ("planner", "first flow", "leader-region flow", "seeded ILP", "strict flow", "compute-only", "co-located")''',
     '''METHODS = ("planner", "leader-region flow", "strict flow", "compute-only", "co-located")'''),
    ('''for m, field in (("planner", "served"), ("compute-only", "served"), ("co-located", "served"),
                 ("first flow", "served_alone"), ("leader-region flow", "served_alone")):''',
     '''for m, field in (("planner", "served"), ("compute-only", "served"), ("co-located", "served"),
                 ("leader-region flow", "served_alone")):'''),
    ('''                      for m in ("planner", "first flow", "leader-region flow", "seeded ILP")}
N["scale_first_infeasible"] = sum(r["method"] == "first flow" and r["detail"] == "FLOW_INFEASIBLE" for r in scale)''',
     '''                      for m in ("planner", "leader-region flow")}'''),
    ('''for m in ("first flow", "leader-region flow", "seeded ILP"):
    xs = {a: [int(r["planned_cost"])''', '''for m in ("leader-region flow",):
    xs = {a: [int(r["planned_cost"])'''),
    ('''src = {"greedy": rec, "compute-only": rec, "co-located": rec, "planner_rec": rec, "first flow": new,
       "leader-region flow": new, "seeded ILP": new, "planner": new, "strict flow": new}''',
     '''src = {"greedy": rec, "compute-only": rec, "co-located": rec, "planner_rec": rec,
       "leader-region flow": new, "planner": new, "strict flow": new}'''),
    ('''for m in ("greedy", "compute-only", "co-located", "first flow", "leader-region flow", "seeded ILP"):
    cost[m] = {}''', '''for m in ("greedy", "compute-only", "co-located", "leader-region flow"):
    cost[m] = {}'''),
    ('''                  for m in ("greedy", "compute-only", "co-located", "first flow", "leader-region flow", "seeded ILP")}''',
     '''                  for m in ("greedy", "compute-only", "co-located", "leader-region flow")}'''),
    ('''                      for m in ("compute-only", "co-located", "first flow", "leader-region flow", "seeded ILP")}''',
     '''                      for m in ("compute-only", "co-located", "leader-region flow")}'''),
    ('''                         ("co-located", rec, "co-located"), ("planner (this run)", new, "planner"), ("first flow", new, "first flow"),
                         ("leader-region flow", new, "leader-region flow"), ("seeded ILP", new, "seeded ILP"),
                         ("strict flow", new, "strict flow")):''',
     '''                         ("co-located", rec, "co-located"), ("planner (this run)", new, "planner"),
                         ("leader-region flow", new, "leader-region flow"), ("strict flow", new, "strict flow")):'''),
    ('''                         ("first flow", new, "first flow"), ("leader-region flow", new, "leader-region flow"),
                         ("seeded ILP", new, "seeded ILP")):''', '''                         ("leader-region flow", new, "leader-region flow")):'''),
    ('''sd = [r for r in new if r["method"] == "seeded ILP"]
N["e2_seeded_limit"] = sum(r["detail"].startswith("FEASIBLE_LIMIT") for r in sd)
N["e2_seeded_worst"] = 100 * (max(float(r["planned_cost"]) / float(r["planner_same_tasks"]) for r in sd) - 1)
N["e2_first_repaired"] = Counter(int(r["detail"].split()[1]) for r in new if r["method"] == "first flow" and r["detail"].startswith("repaired"))
N["e2_first_repaired"] = dict(sorted(N["e2_first_repaired"].items()))
''', ''''''),
    ('''N["edge"] = json.load(open(os.path.join(HERE, "page_tables.json")))''',
     '''N["edge"] = json.load(open(os.path.join(HERE, "page_tables_avg.json")))'''),
])
