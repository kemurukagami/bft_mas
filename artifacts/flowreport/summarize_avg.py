"""The edge-case tables of the results report under the average-case cost model (DECISIONS DEC-102, DEC-103), from
the rows edge_avg.py wrote (throwaway). Writes page_tables_avg.json with the shape report_page.py reads, for the two
methods the report shows (DEC-101): today's planner and Flow ("fair": the leader-region flow with repair). The
column-generation bound of the first study is not rerun (DEC-103), so M_bound is absent.

Usage: python summarize_avg.py [RESULTS_DIR]
"""
import glob
import json
import os
import statistics as st
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
DIR = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "results/avg/edge")

S_CASES = [  # (label, [(family, level), ...]) in the page's order
    ("E2-like (all settings at E2's values)", [("budget", None)]),
    ("Messages free", [("messages", 0)]),
    ("Message prices ×10", [("messages", 10)]),
    ("Message prices ×100", [("messages", 100)]),
    ("Message prices ×1000", [("messages", 1000)]),
    ("Deadlines 1.1× P90", [("deadline", 1.1)]),
    ("Deadlines 1.15× P90", [("deadline", 1.15)]),
    ("Budgets 1.5–2× the cheapest committee", [("budget", 1.5), ("budget", 2.0)]),
    ("Budgets 3×", [("budget", 3.0)]),
    ("CFT or BFT allowed, all agents support CFT", [("modes", 1.0)]),
    ("CFT or BFT allowed, 50% of agents support CFT", [("modes", 0.5)]),
    ("CFT or BFT allowed, 25% of agents support CFT", [("modes", 0.25)]),
    ("Members needed = 90% of free slots", [("capacity", 0.9)]),
    ("Members needed = free slots", [("capacity", 1.0)]),
    ("Fault tolerance f = 1 only", [("fault", 1)]),
    ("f = 3 only (10 members)", [("fault", 3)]),
    ("Skills held by 40% of agents", [("skills", 0.4)]),
    ("Two regions", [("geography", "two")]),
    ("Ties: one region, equal prices", [("ties", 0)]),
]
S_INFEASIBLE = [
    ("Slots 5% short of members needed", [("capacity", 1.05)]),
    ("Deadlines at 1.0× P90", [("deadline", 1.0)]),
    ("Deadlines at 1.05× P90", [("deadline", 1.05)]),
    ("Budgets at the cheapest committee", [("budget", 1.0)]),
]
M_CASES = [
    ("E2-like", [("budget", None)]),
    ("Messages free", [("messages", 0)]),
    ("Message prices ×10", [("messages", 10)]),
    ("Message prices ×100", [("messages", 100)]),
    ("Message prices ×1000", [("messages", 1000)]),
    ("Deadlines 1.05× P90", [("deadline", 1.05)]),
    ("Deadlines 1.1× P90", [("deadline", 1.1)]),
    ("Budgets 5×", [("budget", 5.0)]),
    ("50% of agents support CFT", [("modes", 0.5)]),
    ("25% of agents support CFT", [("modes", 0.25)]),
    ("Members needed = 95% of free slots", [("capacity", 0.95)]),
    ("Members needed = free slots", [("capacity", 1.0)]),
    ("f = 3 only", [("fault", 3)]),
    ("Skills held by 30% of agents", [("skills", 0.3)]),
    ("Agents spread evenly over cities", [("geography", "even")]),
    ("Ties: one region, equal prices", [("ties", 0)]),
]
M_NO_PLAN = [("capacity", 1.05), ("deadline", 1.0)]
L_CASES = [
    ("Deadlines 1.1× P90", [("deadline", 1.1)]),
    ("Deadlines 2× P90", [("deadline", 2.0)]),
    ("E2-like", [("budget", None)]),
    ("50% of agents support CFT", [("modes", 0.5)]),
    ("Members needed = 95% of free slots", [("capacity", 0.95)]),
    ("Message prices ×100", [("messages", 100)]),
    ("f = 2 only", [("fault", 2)]),
    ("Skills held by 40% of agents", [("skills", 0.4)]),
    ("One region", [("geography", "one")]),
    ("Ties: one region, equal prices", [("ties", 0)]),
]


def load(tier):
    rows = {}
    for path in sorted(glob.glob(os.path.join(DIR, f"{tier}_*.jsonl"))):
        for line in open(path):
            r = json.loads(line)
            rows.setdefault((r["family"], json.dumps(r["level"]), r["seed"]), r)    # a batch written twice counts once
    return rows


def batches(rows, cases):
    keys = {(f, json.dumps(lv)) for f, lv in cases}
    return [r for k, r in sorted(rows.items()) if (k[0], k[1]) in keys]


def cost(r, m):
    return r["methods"].get(m, {}).get("cost")


FAIR = "flow2+repair"


def tier_s(rows):
    out = {"S_status": dict(Counter(r["methods"]["exact"]["status"] for r in rows.values()))}
    by_case, feasible_all = [], []
    for label, cases in S_CASES:
        got = batches(rows, cases)
        feas = [r for r in got if r["methods"]["exact"]["status"] == "PLANNED"]
        feasible_all += feas
        row = {"label": label, "batches": len(got)}
        for key, m in (("planner", "planner"), ("fair", FAIR)):
            mine = [r for r in feas if cost(r, m) is not None]
            ratios = [cost(r, m) / r["methods"]["exact"]["cost"] for r in mine]
            row[key] = dict(plans=len(mine), feasible=len(feas), above=100 * (st.mean(ratios) - 1) if ratios else None,
                            optimal=sum(cost(r, m) == r["methods"]["exact"]["cost"] for r in mine),
                            worst=100 * (max(ratios) - 1) if ratios else None)
        by_case.append(row)
    out["S_by_case"] = by_case
    common = [r for r in feasible_all if cost(r, "planner") is not None and cost(r, FAIR) is not None]
    methods = {}
    for key, m in (("planner", "planner"), ("fair", FAIR)):
        planned = [r for r in feasible_all if cost(r, m) is not None]
        methods[key] = dict(plans=len(planned), n=len(common),
                            optimal=sum(cost(r, m) == r["methods"]["exact"]["cost"] for r in planned),
                            above=100 * (st.mean(cost(r, m) / r["methods"]["exact"]["cost"] for r in common) - 1))
    out["S_overall"] = dict(feasible=len(feasible_all), common=len(common), methods=methods,
                            fair_cheaper=sum(cost(r, FAIR) < cost(r, "planner") for r in common),
                            fair_dearer=sum(cost(r, FAIR) > cost(r, "planner") for r in common))
    inf = []
    for label, cases in S_INFEASIBLE:
        got = batches(rows, cases)
        # infeasible: proved by complete enumeration, or by the strict flow where enumeration ran out of time
        none = [r for r in got if r["methods"]["exact"]["status"] == "INFEASIBLE" or r["methods"]["strict"]["proves"]]
        unknown = [r for r in got if r["methods"]["exact"]["status"] not in ("PLANNED", "INFEASIBLE") and r not in none]
        inf.append(dict(label=label, batches=len(got), infeasible=len(none), unknown=len(unknown),
                        by_enumeration=sum(r["methods"]["exact"]["status"] == "INFEASIBLE" for r in none),
                        strict=sum(bool(r["methods"]["strict"]["proves"]) for r in none),
                        planner=sum(r["methods"]["planner"]["status"] == "INFEASIBLE" for r in none),
                        fair_plans=sum(cost(r, FAIR) is not None for r in got if r not in none),
                        planner_plans=sum(cost(r, "planner") is not None for r in got if r not in none)))
    out["S_infeasible"] = inf
    # sanity: no method may beat the optimum, and the strict flow may never claim a feasible batch
    for r in rows.values():
        ex = r["methods"]["exact"]
        if ex["status"] == "PLANNED":
            for m in ("planner", FAIR):
                assert cost(r, m) is None or cost(r, m) >= ex["cost"], (r["family"], r["level"], r["seed"], m)
            assert not r["methods"]["strict"]["proves"], (r["family"], r["level"], r["seed"])
    return out


def ratio_rows(rows, cases_list):
    out = []
    for label, cases in cases_list:
        got = batches(rows, cases)
        both = [r for r in got if cost(r, "planner") is not None and cost(r, FAIR) is not None]
        ratios = [cost(r, FAIR) / cost(r, "planner") for r in both]
        out.append(dict(label=label, n=len(got), planner_plans=sum(cost(r, "planner") is not None for r in got),
                        fair=dict(plans=sum(cost(r, FAIR) is not None for r in got), n=len(got),
                                  ratio=st.mean(ratios) if ratios else None,
                                  lo=min(ratios) if ratios else None, hi=max(ratios) if ratios else None)))
    return out


def timing(rows, none_keys):
    def spread(xs):
        return dict(median=st.median(xs), lo=min(xs), hi=max(xs), n=len(xs)) if xs else None
    plan_rows = [r for k, r in rows.items() if (k[0], json.loads(k[1])) not in none_keys]
    out = {"planner": spread([r["methods"]["planner"]["seconds"] for r in plan_rows]),
           "fair_flow": spread([r["methods"][FAIR]["seconds"] for r in plan_rows]),
           "strict": spread([r["methods"]["strict"]["seconds"] for r in plan_rows]),
           "batches": len(plan_rows),
           "fair_faster": sum(r["methods"][FAIR]["seconds"] < r["methods"]["planner"]["seconds"] for r in plan_rows)}
    none = {}
    for f, lv in none_keys:
        for k, r in rows.items():
            if (k[0], json.loads(k[1])) == (f, lv):
                m = r["methods"]
                none[f"{f} {lv}"] = dict(planner=[round(m["planner"]["seconds"], 2), m["planner"]["status"]],
                                         fair_flow=[round(m[FAIR]["seconds"], 2), m[FAIR]["status"]],
                                         strict=[round(m["strict"]["seconds"], 2), bool(m["strict"]["proves"])])
    out["none"] = none
    return out


def main():
    S, M, L = load("S"), load("M"), load("L")
    out = tier_s(S)
    out["M_by_case"] = ratio_rows(M, M_CASES)
    out["M_none"] = [f"{f} {lv}" for f, lv in M_NO_PLAN]
    out["L"] = ratio_rows(L, L_CASES)
    out["T_M"] = timing(M, M_NO_PLAN)
    out["T_L"] = timing(L, [])
    out["counts"] = {"S": len(S), "M": len(M), "L": len(L)}
    json.dump(out, open(os.path.join(HERE, "page_tables_avg.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k in ("S_status", "S_overall", "counts")}, indent=1))
    for r in out["S_by_case"]:
        print(f"  {r['label'][:44]:44s} feas {r['planner']['feasible']:2d}  planner {r['planner']['plans']:2d} "
              f"{(r['planner']['above'] or 0):5.2f}%  Flow {r['fair']['plans']:2d} {(r['fair']['above'] or 0):5.2f}%")
    for r in out["S_infeasible"]:
        print("  ", r)
    for name in ("M_by_case", "L"):
        for r in out[name]:
            print(f"  {name} {r['label'][:40]:40s} planner {r['planner_plans']}/{r['n']}  Flow {r['fair']['plans']}/{r['n']} "
                  f"{r['fair']['ratio']}")
    print(json.dumps(out["T_M"], indent=0)[:800])
    print(json.dumps(out["T_L"], indent=0)[:600])


if __name__ == "__main__":
    main()
