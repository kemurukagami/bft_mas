"""X28: prints the numbers recorded in DESIGN.md section 7 from sim_sweep.py's and net_timing.py's CSV files.

    timeout 300 conda run -n bft-mas python prototypes/protocol_timing/summary.py SIM.csv NET.csv
"""

import csv
from collections import defaultdict
from statistics import median
import sys


def simulator(path):
    rows = list(csv.DictReader(open(path)))
    print("Simulator: decision time in ms (planner's bound; textbook estimate), by mode, f and link delay")
    cases = ["normal", "wrong_leader", "crash_leader", "crash_leaders", "crash_others", "silent_leaders"]
    print("mode f n link " + " ".join(f"{c:>14}" for c in cases) + "     bound  textbook")
    table = defaultdict(dict)
    for r in rows:
        table[r["mode"], int(r["f"]), r["n"], int(r["link_ms"])][r["case"]] = r
    for (mode, f, n, d), by in sorted(table.items(), key=lambda kv: (kv[0][0] != "cft", kv[0][1], kv[0][3])):
        cells = [f"{float(by[c]['decided_ms']):>9.0f} v{by[c]['view']:<3}" if c in by and by[c]["decided_ms"] else
                 f"{'-':>14}" for c in cases]
        any_row = next(iter(by.values()))
        print(f"{mode} {f} {n:>2} {d:>4} " + " ".join(cells) + f" {any_row['bound_ms']:>9} {any_row['textbook_ms']:>9}")
    worst = max(rows, key=lambda r: float(r["decided_ms"]) / float(r["bound_ms"]))
    print(f"all {len(rows)} runs decided: {all(r['state'] == 'SUCCEEDED' for r in rows)}; none past the bound: "
          f"{all(float(r['decided_ms']) <= float(r['bound_ms']) for r in rows)}; closest {worst['decided_ms']} of "
          f"{worst['bound_ms']} ms ({worst['mode']} f={worst['f']} link={worst['link_ms']} {worst['case']})")
    print("model calls (runs + checks + rankings) and protocol messages, link 2 ms:")
    for (mode, f, n, d), by in sorted(table.items(), key=lambda kv: (kv[0][0] != "cft", kv[0][1])):
        if d == 2:
            print(f"  {mode} f={f}: " + ", ".join(
                f"{c} {int(by[c]['runs']) + int(by[c]['checks']) + int(by[c]['rankings'])} calls "
                f"{by[c]['protocol_messages']} msgs" for c in cases if c in by))


def network(path):
    rows = list(csv.DictReader(open(path)))
    print("\nNetworked runtime on one machine: time from dispatch to decision, ms")
    groups = defaultdict(list)
    totals = {}
    for r in rows:
        key = (r["mode"], int(r["f"]), r["n"], int(r["run_ms"]))
        if r["repeat"] == "all":
            totals[key] = (int(r["protocol_messages"]), r["run_status"])
        else:
            groups[key].append(r)
    print("mode f  n run_ms  runs  first  median(later)  min  max   status   msgs/run  nodes")
    for key in sorted(groups, key=lambda k: (k[3], k[0] != "cft", k[1])):
        runs = groups[key]
        ok = all(r["run_status"] == "COMPLETED" for r in runs)
        times = [float(r["decided_ms"]) for r in runs if r["decided_ms"]]
        later = times[1:]
        messages, nodes = totals.get(key, (0, "?"))
        print(f"{key[0]} {key[1]} {key[2]:>2} {key[3]:>6} {len(runs):>5} {times[0]:>6.1f} {median(later):>14.1f} "
              f"{min(later):>4.0f} {max(later):>4.0f}  {'all ok' if ok else 'FAILED'} {messages / len(runs):>9.1f}  {nodes}")


if __name__ == "__main__":
    simulator(sys.argv[1])
    network(sys.argv[2])
