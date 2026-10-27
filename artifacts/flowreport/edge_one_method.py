"""One method of edge_avg.py on one batch, so that a batch whose methods together exceed five minutes can be split into
separate program runs (CLAUDE.md). Usage: python edge_one_method.py OUT.json TIER FAMILY LEVEL SEED planner|flow|strict"""
import json
import sys
import time

from methods import ilp, snapshot, strict_proof                    # sets sys.path: this worktree's package
from flow2 import flow2_method
from gen import instance
from edge_avg import level_of

out, tier, family, level, seed, method = sys.argv[1], sys.argv[2], sys.argv[3], level_of(sys.argv[4]), int(sys.argv[5]), sys.argv[6]
data = instance(tier, family, level, seed)
t = time.perf_counter()
if method == "planner":
    row, _ = ilp(snapshot(data))
    row = {k: row[k] for k in ("status", "reason", "seconds", "cost", "solver") if k in row}
elif method == "flow":
    snap = snapshot(data)
    _, row, _ = flow2_method(data, snap)
else:
    proof = strict_proof(snapshot(data))
    row = {"proves": proof["proves"], "seconds": proof["seconds"]}
row["wall"] = time.perf_counter() - t
json.dump({"tier": tier, "family": family, "level": level, "seed": seed, "method": method, "row": row}, open(out, "w"), default=str)
print(method, json.dumps(row, default=str))
