"""Old flow vs leader-region flow (flow2), joined with the stored results (throwaway). Usage: python summarize2.py S|M|L"""
import glob
import json
import os
import statistics
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from gen import FAMILIES                                                     # noqa: E402
from summarize import colgen_rows                                            # noqa: E402


def load(prefix):
    rows = {}
    for path in glob.glob(os.path.join(HERE, "results", f"{prefix}_*.jsonl")):
        for line in open(path):
            r = json.loads(line)
            rows[r["family"], json.dumps(r["level"]), r["seed"]] = r
    return rows


def joined(tier):
    old, new = load(tier), load(f"F2_{tier}")
    out = defaultdict(list)
    for k, r in old.items():
        if k not in new:
            continue
        m = dict(r["methods"])
        m.update(new[k]["methods"])
        base = "bounded" if tier == "S" else "planner"
        if "seeded" not in m:
            m["seeded"] = dict(m[base])
        if "seeded2" not in m:
            m["seeded2"] = dict(m[base])
        m["flow alone"] = dict(m["flow+repair"]) if m["flow"]["status"] == "ALL_SERVED" else dict(status="NO_PLAN")
        m["flow2 alone"] = dict(m["flow2"]) if m["flow2"]["status"] == "ALL_SERVED" else dict(status="NO_PLAN")
        out[k[0], k[1]].append(dict(r, methods=m))
    return out


def stat(xs):
    return f"{100 * (statistics.mean(xs) - 1):5.1f}%" if xs else "    - "


S_METHODS = ("bounded", "flow alone", "flow+repair", "flow2 alone", "flow2+repair", "seeded", "seeded2")


def tier_s(rows):
    print(f"{'family':9s} {'level':6s} {'feas':>4s} | " + " | ".join(f"{m:>14s}" for m in S_METHODS))
    print(f"{'':21s} | per method: plans, mean % above the optimum over the batches it planned")
    total = Counter()
    for family, levels in FAMILIES.items():
        for level in levels:
            batch = rows.get((family, json.dumps(level)), [])
            if not batch:
                continue
            feas = [r for r in batch if r["methods"]["exact"]["status"] == "PLANNED"]
            cells = []
            for m in S_METHODS:
                got = [r for r in feas if "cost" in r["methods"].get(m, {})]
                ratio = [r["methods"][m]["cost"] / r["methods"]["exact"]["cost"] for r in got]
                opt = sum(r["methods"][m]["cost"] == r["methods"]["exact"]["cost"] for r in got)
                total[m, "plans"] += len(got)
                total[m, "opt"] += opt
                cells.append(f"{len(got):2d} {opt:2d}o {stat(ratio)}")
            total["feasible"] += len(feas)
            print(f"{family:9s} {str(level):6s} {len(feas):4d} | " + " | ".join(f"{c:>14s}" for c in cells))
    print(f"\nall feasible batches: {total['feasible']}; plans / optimal: "
          + ", ".join(f"{m} {total[m, 'plans']}/{total[m, 'opt']}" for m in S_METHODS))


M_METHODS = ("planner", "flow+repair", "flow2+repair", "seeded", "seeded2")


def tier_m(rows, tier):
    cg = colgen_rows(tier) if tier == "M" else {}
    print(f"{'family':9s} {'level':6s} n | plans: " + " ".join(M_METHODS) + " | ratio to planner: flow+repair flow2+repair "
          "seeded seeded2 | flow2 solves, shortage rounds, seconds")
    for family, levels in FAMILIES.items():
        for level in levels:
            batch = rows.get((family, json.dumps(level)), [])
            if not batch:
                continue
            plans = [sum("cost" in r["methods"].get(m, {}) for r in batch) for m in M_METHODS]

            def vs(m):
                xs = [r["methods"][m]["cost"] / r["methods"]["planner"]["cost"] for r in batch
                      if "cost" in r["methods"].get(m, {}) and "cost" in r["methods"]["planner"]]
                return f"{statistics.mean(xs):.3f}" if xs else "  -  "
            f2 = [r["methods"]["flow2"] for r in batch]
            secs = statistics.median(r["methods"]["flow2+repair"]["seconds"] for r in batch)
            print(f"{family:9s} {str(level):6s} {len(batch)} | " + " ".join(f"{p}" for p in plans) + " | "
                  + " ".join(vs(m) for m in ("flow+repair", "flow2+repair", "seeded", "seeded2"))
                  + f" | {max(x['solves'] for x in f2)} {max(x['shortage_rounds'] for x in f2)} {secs:.1f}s"
                  + f"  flow2 missed {dict(sum((Counter(x['missed']) for x in f2), Counter()))}")
            for r in batch:
                c = cg.get((family, json.dumps(level), r["seed"]))
                b = c and c.get("bound")
                if b and b > 0:
                    over = lambda m: (f"{r['methods'][m]['cost'] / b - 1:.4f}" if "cost" in r["methods"].get(m, {}) else "-")
                    print(f"    bound {b:,.0f} ({'converged' if c['converged'] else 'NOT converged'}): over bound "
                          + ", ".join(f"{m} {over(m)}" for m in M_METHODS)
                          + f", colgen {c['colgen'] / b - 1 if c.get('colgen') else float('nan'):.4f}")


if __name__ == "__main__":
    tier = sys.argv[1]
    rows = joined(tier)
    if tier == "S":
        tier_s(rows)
    else:
        tier_m(rows, tier)
