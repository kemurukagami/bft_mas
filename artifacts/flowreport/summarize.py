"""Tables from results/*.jsonl (throwaway). Usage: python summarize.py TIER [json]"""
import glob
import json
import os
import statistics
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from gen import FAMILIES                                                     # noqa: E402


def load(tier):
    rows = defaultdict(list)
    for path in glob.glob(os.path.join(HERE, "results", f"{tier}_*.jsonl")):
        for line in open(path):
            r = json.loads(line)
            rows[r["family"], json.dumps(r["level"])].append(r)
    return rows


def ratios(batch, method, ref):
    out = []
    for r in batch:
        m = r["methods"].get(method, {})
        if "cost" in m and ref(r):
            out.append(m["cost"] / ref(r))
    return out


def fmt(xs):
    if not xs:
        return "-"
    return f"{statistics.mean(xs):.3f}/{max(xs):.3f}"


def flow_alone(r):
    """flow with no repair: a plan only when every task's members had a valid leader."""
    f, fr = r["methods"]["flow"], r["methods"]["flow+repair"]
    return dict(fr, status="PLANNED") if f["status"] == "ALL_SERVED" else dict(status="NO_PLAN")


def tier_s(rows):
    table = []
    for family, levels in FAMILIES.items():
        for level in levels:
            batch = rows.get((family, json.dumps(level)), [])
            if not batch:
                continue
            for r in batch:
                r["methods"]["flow alone"] = flow_alone(r)
                if "seeded" not in r["methods"]:          # flow gave no committees: the seeded pool is the bounded pool
                    r["methods"]["seeded"] = dict(r["methods"]["bounded"])
            feas = [r for r in batch if r["methods"]["exact"]["status"] == "PLANNED"]
            infeas = [r for r in batch if r["methods"]["exact"]["status"] == "INFEASIBLE"]
            opt = lambda r: r["methods"]["exact"]["cost"]
            line = dict(family=family, level=level, n=len(batch), feasible=len(feas), infeasible=len(infeas))
            for m in ("bounded", "flow alone", "flow+repair", "seeded"):
                got = [r for r in feas if "cost" in r["methods"].get(m, {})]
                line[m] = dict(plans=len(got), optimal=sum(r["methods"][m]["cost"] == opt(r) for r in got),
                               ratio=ratios(feas, m, opt))
            line["served"] = [r["methods"]["flow"]["served"] / r["tasks"] for r in feas]
            line["missed"] = sum((Counter(r["methods"]["flow"].get("missed", {})) for r in feas), Counter())
            line["flow_infeasible_on_feasible"] = sum(r["methods"]["flow"]["status"] == "FLOW_INFEASIBLE" for r in feas)
            line["proofs"] = dict(bounded=sum(r["methods"]["bounded"]["status"] == "INFEASIBLE" for r in infeas),
                                  strict=sum(r["methods"]["strict"]["proves"] for r in infeas),
                                  either=sum(r["methods"]["bounded"]["status"] == "INFEASIBLE" or r["methods"]["strict"]["proves"]
                                             for r in infeas))
            line["bounded_unresolved"] = sum(r["methods"]["bounded"]["status"] == "UNRESOLVED" for r in feas)
            line["seconds"] = {m: statistics.median(r["methods"][m]["seconds"] for r in batch if m in r["methods"])
                               for m in ("exact", "bounded", "flow+repair")}
            table.append(line)
    return table


def print_s(table):
    print(f"{'family':9s} {'level':6s} {'feas':>5s} {'inf':>4s} | {'bounded':>17s} | {'flow alone':>17s} | "
          f"{'flow+repair':>17s} | {'seeded':>17s} | served  proofs b/s/any of inf")
    print(f"{'':22s} | plans opt  mean/max ratio (x4)")
    for l in table:
        cells = []
        for m in ("bounded", "flow alone", "flow+repair", "seeded"):
            x = l[m]
            cells.append(f"{x['plans']:2d} {x['optimal']:2d} {fmt(x['ratio']):>11s}")
        served = f"{statistics.mean(l['served']):.2f}" if l["served"] else "-"
        p = l["proofs"]
        print(f"{l['family']:9s} {str(l['level']):6s} {l['feasible']:5d} {l['infeasible']:4d} | " + " | ".join(cells)
              + f" | {served:5s}  {p['bounded']}/{p['strict']}/{p['either']} of {l['infeasible']}"
              + (f"  missed {dict(l['missed'])}" if l["missed"] else "")
              + (f"  flowinf {l['flow_infeasible_on_feasible']}" if l["flow_infeasible_on_feasible"] else "")
              + (f"  b-unres {l['bounded_unresolved']}" if l["bounded_unresolved"] else ""))


def colgen_rows(tier):
    out = {}
    # CG2_: reruns on a quieter machine (150 s); they replace the first runs of the same batch
    for path in (sorted(glob.glob(os.path.join(HERE, "results", f"CG_{tier}_*.json")))
                 + sorted(glob.glob(os.path.join(HERE, "results", f"CG2_{tier}_*.json")))):
        text = open(path).read().strip()
        if text and text.splitlines()[-1].startswith("{"):
            r = json.loads(text.splitlines()[-1])
            out[r["family"], json.dumps(r["level"]), r["seed"]] = r
    return out


def tier_m(rows, cg):
    table = []
    for family, levels in FAMILIES.items():
        for level in levels:
            batch = rows.get((family, json.dumps(level)), [])
            if not batch:
                continue
            for r in batch:
                r["methods"]["flow alone"] = flow_alone(r)
                if "seeded" not in r["methods"]:
                    r["methods"]["seeded"] = dict(r["methods"]["planner"])
            line = dict(family=family, level=level, n=len(batch))
            for m in ("planner", "flow alone", "flow+repair", "seeded"):
                got = [r for r in batch if "cost" in r["methods"].get(m, {})]
                secs = [r["methods"][m].get("seconds_total", r["methods"][m].get("seconds")) for r in batch if m in r["methods"]]
                line[m] = dict(plans=len(got), status=Counter(r["methods"].get(m, {}).get("status") for r in batch),
                               seconds=statistics.median(secs) if secs and m != "flow alone" else None)
            best = lambda r: min((r["methods"][m]["cost"] for m in ("planner", "flow+repair", "seeded")
                                  if "cost" in r["methods"].get(m, {})), default=None)
            line["vs_planner"] = {m: ratios(batch, m, lambda r: r["methods"]["planner"].get("cost"))
                                  for m in ("flow+repair", "seeded")}
            line["vs_best"] = {m: ratios(batch, m, best) for m in ("planner", "flow+repair", "seeded")}
            line["served"] = [r["methods"]["flow"]["served"] / r["tasks"] for r in batch]
            line["missed"] = sum((Counter(r["methods"]["flow"].get("missed", {})) for r in batch), Counter())
            line["proofs"] = dict(planner=sum(r["methods"]["planner"]["status"] == "INFEASIBLE" for r in batch),
                                  strict=sum(r["methods"]["strict"]["proves"] for r in batch))
            cgs = [cg[family, json.dumps(level), r["seed"]] for r in batch if (family, json.dumps(level), r["seed"]) in cg]
            line["colgen"] = cgs
            table.append(line)
    return table


def print_m(table):
    print(f"{'family':9s} {'level':6s} n | plans: planner flow-alone flow+repair seeded | flow+repair/planner  "
          f"seeded/planner | served | proofs p/s | seconds planner, flow+repair, seeded")
    for l in table:
        p = [l[m]["plans"] for m in ("planner", "flow alone", "flow+repair", "seeded")]
        served = f"{statistics.mean(l['served']):.3f}" if l["served"] else "-"
        sec = [l[m]["seconds"] for m in ("planner", "flow+repair", "seeded")]
        print(f"{l['family']:9s} {str(l['level']):6s} {l['n']} | {p[0]} {p[1]} {p[2]} {p[3]} | "
              f"{fmt(l['vs_planner']['flow+repair']):>11s}  {fmt(l['vs_planner']['seeded']):>11s} | {served} | "
              f"{l['proofs']['planner']}/{l['proofs']['strict']} | "
              + ", ".join("-" if x is None else f"{x:.1f}" for x in sec)
              + (f"  missed {dict(l['missed'])}" if l["missed"] else "")
              + f"  status {dict(l['planner']['status'])}/{dict(l['flow+repair']['status'])}")
        for c in l["colgen"]:
            b = c.get("bound")
            if b and b > 0:
                print(f"    colgen {l['family']} {l['level']} seed {c['seed']}: bound {b:,.0f} ({'converged' if c['converged'] else 'not converged'},"
                      f" {c['rounds']} rounds); over bound: planner {c['planner'] / b - 1 if c['planner'] else float('nan'):.4f}, "
                      f"flow+repair {(c['flow_repair'] / b - 1) if c['flow_repair'] else float('nan'):.4f}, "
                      f"seeded {(c['seeded'] / b - 1) if c['seeded'] else float('nan'):.4f}, "
                      f"colgen {(c['colgen'] / b - 1) if c['colgen'] else float('nan'):.4f}")


if __name__ == "__main__":
    tier = sys.argv[1]
    rows = load(tier)
    if tier == "S":
        table = tier_s(rows)
        if len(sys.argv) > 2:
            json.dump(table, open(os.path.join(HERE, "results", "S_summary.json"), "w"), default=list)
        print_s(table)
    else:
        table = tier_m(rows, colgen_rows(tier))
        if len(sys.argv) > 2:
            json.dump(table, open(os.path.join(HERE, "results", f"{tier}_summary.json"), "w"), default=list)
        print_m(table)
