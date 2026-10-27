"""Join edge_one_method.py's results for M deadline 1.0 seed 1 into the row edge_avg.py would have written. The planner
did not finish within five minutes, alone or with the others, so it is recorded as OVER_5_MINUTES (throwaway)."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
d = os.path.join(HERE, "results/avg/edge_split/")
flow = json.load(open(d + "M_deadline_1.0_1_flow.json"))["row"]
strict = json.load(open(d + "M_deadline_1.0_1_strict.json"))["row"]
row = {"tier": "M", "family": "deadline", "level": 1.0, "seed": 1, "split": True,
       "methods": {"planner": {"status": "OVER_5_MINUTES", "seconds": 300.0},
                   "flow2+repair": flow, "strict": strict}}
open(os.path.join(HERE, "results/avg/edge/M_deadline_1.0_1.jsonl"), "w").write(json.dumps(row) + "\n")
print(row)
for line in open(os.path.join(HERE, "results/avg/edge/M_capacity_1.05_1.jsonl")):
    r = json.loads(line)
    print("capacity 1.05:", {k: (v.get("status"), v.get("proves"), round(v["seconds"], 2)) for k, v in r["methods"].items()})
