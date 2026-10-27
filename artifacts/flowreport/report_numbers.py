"""Every number the report states, computed from the result files (throwaway). Writes report_numbers.json."""
import json
import os
import statistics as st
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import report_figs as F                                              # noqa: E402  (read(), hubs(), stages_table())

N = {}


def pct_above(xs):
    return 100 * (st.mean(xs) - 1) if xs else None


# ---- E3 small: against the optimum --------------------------------------------------------------------------------
small = F.read(os.path.join(F.DATA, "e3/small_*.csv"))
for r in small:
    r["method"] = F.RULE.get(r["method"], r["method"])
key = lambda r: (r["agents"], r["distribution"], r["seed"])
optimum = {key(r): int(r["planned_cost"]) for r in small if r["method"] == "optimum" and r["status"] == "PLANNED"}
N["small_batches"] = len({key(r) for r in small})
N["small_known"] = len(optimum)
N["small_unknown_status"] = dict(Counter(r["status"] for r in small if r["method"] == "optimum" and key(r) not in optimum))
res = {}
for m in ("planner", "leader-region flow", "compute-only", "co-located"):
    mine = [r for r in small if r["method"] == m and key(r) in optimum]
    full = [r for r in mine if r["served"] == r["tasks"]]
    ratios = [int(r["planned_cost"]) / optimum[key(r)] for r in full]
    res[m] = dict(full=len(full), n=len(mine), above=pct_above(ratios), worst=100 * (max(ratios) - 1) if ratios else None,
                  optimal=sum(int(r["planned_cost"]) == optimum[key(r)] for r in full))
N["small"] = res
# the flows on the batches without a known optimum: do they plan?
N["small_unknown_plans"] = {m: sum(1 for r in small if r["method"] == m and key(r) not in optimum and r["status"] == "PLANNED")
                            for m in ("planner", "leader-region flow")}

# ---- E3 recorded: stages --------------------------------------------------------------------------------------------
N["stages"] = F.stages_table()
hub = F.hubs()
N["hub_time"] = {a: dict(lo=min(r["total_s"] for r in hub if r["agents"] == a and r["width_km"] == 150),
                         hi=max(r["total_s"] for r in hub if r["agents"] == a and r["width_km"] == 150))
                 for a in sorted({r["agents"] for r in hub})}
N["hub_batches"] = len(hub)
w150 = [r for r in hub if r["width_km"] == 150]
N["hub_sizes"] = sorted({r["agents"] for r in w150})
N["hub_seeds"] = {w: len({r["seed"] for r in hub if r["width_km"] == w and r["agents"] == 1000})
                  for w in sorted({r["width_km"] for r in hub if r["agents"] == 1000})}
N["hub_status"] = dict(Counter(r["status"] for r in hub))
for name, keep in (("fit", lambda a: True), ("fit_low", lambda a: a <= 500), ("fit_high", lambda a: a >= 500)):
    N[name] = {s: F.fit([(r["agents"], r["total_s"]) for r in w150 if r["task_percent"] == s and keep(r["agents"])])
               for s in (10, 20, 30)}
N["hub_median"] = {s: {a: st.median(r["total_s"] for r in w150 if r["task_percent"] == s and r["agents"] == a)
                       for a in N["hub_sizes"]} for s in (10, 20, 30)}
N["hub_dist_median"] = {d: {a: st.median(r["total_s"] for r in w150 if r["distribution"] == d and r["agents"] == a)
                            for a in N["hub_sizes"]} for d in ("even", "uneven")}
N["hub_stage_by_size"] = {a: {k: st.median(r[k] for r in w150 if r["agents"] == a)
                              for k in ("cluster_s", "parse_s", "generate_s", "solve_s", "validate_s", "total_s")}
                          for a in N["hub_sizes"]}
N["hub_pool_by_size"] = {a: st.median(int(r["pool"]) for r in w150 if r["agents"] == a) for a in N["hub_sizes"]}
N["hub_tasks_by_size"] = {a: sorted({r["tasks"] for r in w150 if r["agents"] == a}) for a in N["hub_sizes"]}
N["hub_load"] = (min(float(r["load_1min"]) for r in hub), max(float(r["load_1min"]) for r in hub))
brute = [r for r in F.read(F.E3_BRUTE) if r["exact_status"] == "PLANNED" and float(r["exact_generate_s"]) > 0.5]
rate = sum(int(r["possible_committees"]) for r in brute) / sum(float(r["exact_generate_s"]) for r in brute)
N["brute_rate"] = rate
N["brute_years"] = {a: st.median(float(r["possible_committees"]) for r in w150 if r["agents"] == a) / rate / (365.25 * 86400)
                    for a in N["hub_sizes"]}
N["small_agents"] = sorted({int(r["agents"]) for r in small})
N["small_known_agents"] = sorted({int(k[0]) for k in optimum})
N["small_seeds"] = sorted({int(r["seed"]) for r in small})
N["hub_max_committees"] = max(float(r["possible_committees"]) for r in hub)

# ---- E3 scale: every method -----------------------------------------------------------------------------------------
scale = F.read(os.path.join(F.DATA, "e3/scale_*.csv"))
for r in scale:
    r["method"] = F.RULE.get(r["method"], r["method"])
N["scale_batches"] = len({(r["agents"], r["task_percent"], r["distribution"], r["width_km"], r["seed"]) for r in scale})
METHODS = ("planner", "leader-region flow", "strict flow", "compute-only", "co-located")
w150 = [r for r in scale if r["width_km"] == "150"]
sizes = sorted({int(r["agents"]) for r in w150})
N["scale_sizes"] = sizes
N["scale_time150"] = {m: {a: st.median(float(r["seconds"]) for r in w150 if r["method"] == m and int(r["agents"]) == a)
                          for a in sizes if any(r["method"] == m and int(r["agents"]) == a for r in w150)} for m in METHODS}
big = [r for r in scale if r["agents"] == "1000"]
widths = sorted({int(r["width_km"]) for r in big})
N["scale_widths"] = widths
N["scale_regions"] = {w: (min(int(r["regions"]) for r in big if int(r["width_km"]) == w),
                          max(int(r["regions"]) for r in big if int(r["width_km"]) == w)) for w in widths}
N["scale_time1000"] = {m: {w: st.median(float(r["seconds"]) for r in big if r["method"] == m and int(r["width_km"]) == w)
                           for w in widths if any(r["method"] == m and int(r["width_km"]) == w for r in big)} for m in METHODS}
served = {}
for m, field in (("planner", "served"), ("compute-only", "served"), ("co-located", "served"),
                 ("leader-region flow", "served_alone")):
    served[m] = {a: 100 * st.mean(int(r[field]) / int(r["tasks"]) for r in w150 if r["method"] == m and int(r["agents"]) == a)
                 for a in sizes}
N["scale_served"] = served
N["scale_planned"] = {m: [sum(r["status"] == "PLANNED" for r in scale if r["method"] == m), sum(r["method"] == m for r in scale)]
                      for m in ("planner", "leader-region flow")}
N["scale_strict_proofs"] = sum(r["method"] == "strict flow" and r["status"] == "PROVES_INFEASIBLE" for r in scale)
ratio = {}
for m in ("leader-region flow",):
    xs = {a: [int(r["planned_cost"]) / int(r["reference_same_tasks"]) for r in w150 if r["method"] == m and int(r["agents"]) == a
              and r["status"] == "PLANNED" and r["reference_same_tasks"]] for a in sizes}
    ratio[m] = {a: st.median(v) for a, v in xs.items() if v}
    xs = [int(r["planned_cost"]) / int(r["reference_same_tasks"]) for r in big if r["method"] == m and r["status"] == "PLANNED"
          and r["reference_same_tasks"] and r["width_km"] == "50"]
    ratio[m]["50km"] = st.median(xs) if xs else None
N["scale_ratio"] = ratio
N["scale_load"] = (min(float(r["load_1min"]) for r in scale), max(float(r["load_1min"]) for r in scale))

# ---- E2 ---------------------------------------------------------------------------------------------------------
rec, new = F.e2_rows()
N["e2_batches"] = len({(r["agents"], r["tasks"], r["seed"], r["message_factor"]) for r in new})
src = {"greedy": rec, "compute-only": rec, "co-located": rec, "planner_rec": rec,
       "leader-region flow": new, "planner": new, "strict flow": new}
cost = {}
for m in ("greedy", "compute-only", "co-located", "leader-region flow"):
    cost[m] = {}
    for f in (1, 10, 100):
        xs = [float(r["planned_cost"]) / float(r["planner_same_tasks"]) for r in src[m] if r["method"] == m
              and r["message_factor"] == f and r["planner_same_tasks"] and r["planned_cost"]]
        cost[m][f] = dict(median=st.median(xs), lo=min(xs), hi=max(xs), n=len(xs), cheaper=sum(x < 1 - 1e-12 for x in xs))
N["e2_cost"] = cost
N["e2_served"] = {m: 100 * st.mean(int(r["served"]) / r["tasks"] for r in src[m] if r["method"] == m and r["message_factor"] == 1)
                  for m in ("greedy", "compute-only", "co-located", "leader-region flow")}
N["e2_served_all"] = {m: 100 * st.mean(int(r["served"]) / r["tasks"] for r in src[m] if r["method"] == m)
                      for m in ("compute-only", "co-located", "leader-region flow")}
pools = sorted({r["agents"] for r in new})
N["e2_pools"] = pools
tm = {}
for label, source, m in (("planner (recorded run)", rec, "planner"), ("greedy", rec, "greedy"), ("compute-only", rec, "compute-only"),
                         ("co-located", rec, "co-located"), ("planner (this run)", new, "planner"),
                         ("leader-region flow", new, "leader-region flow"), ("strict flow", new, "strict flow")):
    tm[label] = {a: st.median(float(r["seconds"]) for r in source if r["method"] == m and r["agents"] == a) for a in pools}
    tm[label]["max"] = max(float(r["seconds"]) for r in source if r["method"] == m)
N["e2_time"] = tm
share = {}
for label, source, m in (("planner", new, "planner"), ("compute-only", rec, "compute-only"), ("co-located", rec, "co-located"),
                         ("leader-region flow", new, "leader-region flow")):
    share[label] = {f: 100 * st.median(float(r["message_cost"]) / float(r["planned_cost"]) for r in source
                                       if r["method"] == m and r["message_factor"] == f and r["planned_cost"]) for f in (1, 10, 100)}
N["e2_share"] = share
N["e2_planner_check"] = all(r["e2_planner_cost"] and int(r["e2_planner_cost"]) == int(r["planned_cost"]) for r in new if r["method"] == "planner")
N["e2_load"] = (min(float(r["load_1min"]) for r in new), max(float(r["load_1min"]) for r in new))

# ---- edge cases -------------------------------------------------------------------------------------------------
N["edge"] = json.load(open(os.path.join(HERE, "page_tables_avg.json")))

json.dump(N, open(os.path.join(HERE, "report_numbers.json"), "w"), indent=1, default=str)
print("wrote report_numbers.json")
