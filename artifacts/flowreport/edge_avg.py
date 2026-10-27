"""The edge cases under the average-case cost model (DECISIONS DEC-102, DEC-103), rebuilt for the methods the report
shows (DEC-101): today's planner, Flow (the leader-region flow) with repair, and the strict flow proof; at 16 agents
also the exact optimum (complete enumeration). The original driver and its column-generation bound were in a scratchpad
that is gone; gen.py builds the same families.

Tiers (gen.TIERS): S = 16 agents (the planner is its bounded search; the exact planner gives the optimum),
M = 200 agents and L = 1,000 agents (the planner with its defaults). Each batch is one JSON line:
{"tier", "family", "level", "seed", "methods": {name: {"status", "cost"?, "seconds", ...}}}.

Usage: python edge_avg.py OUT.jsonl TIER FAMILY LEVEL SEED[,SEED...] [FAMILY LEVEL SEEDS ...]
(LEVEL None, a number, or a geography name). Keep each program run under five minutes (CLAUDE.md).
"""
import json
import sys
import time

from methods import ilp, snapshot, strict_proof                    # sets sys.path: this worktree's package
from flow2 import flow2_method
from gen import instance


def level_of(text):
    if text == "None":
        return None
    try:
        return int(text)
    except ValueError:
        try:
            return float(text)
        except ValueError:
            return text


def run(tier, family, level, seed):
    data = instance(tier, family, level, seed)
    methods = {}
    if tier == "S":
        exact, _ = ilp(snapshot(data, search="exact", generation_limit=10**7))
        methods["exact"] = {k: exact[k] for k in ("status", "reason", "seconds", "cost") if k in exact}
        planner, _ = ilp(snapshot(data, search="bounded"))
    else:
        planner, _ = ilp(snapshot(data))
    methods["planner"] = {k: planner[k] for k in ("status", "reason", "seconds", "cost", "solver") if k in planner}
    snap = snapshot(data)
    alone, repaired, _ = flow2_method(data, snap)
    methods["flow2"] = {k: (dict(v) if k == "missed" else v) for k, v in alone.items() if k not in ("phase",)}
    methods["flow2+repair"] = {k: v for k, v in repaired.items()}
    proof = strict_proof(snap)
    methods["strict"] = {"proves": proof["proves"], "seconds": proof["seconds"]}
    return {"tier": tier, "family": family, "level": level, "seed": seed, "methods": methods}


def main():
    out, tier, rest = sys.argv[1], sys.argv[2], sys.argv[3:]
    with open(out, "a") as fh:
        for i in range(0, len(rest), 3):
            family, level, seeds = rest[i], level_of(rest[i + 1]), [int(x) for x in rest[i + 2].split(",")]
            for seed in seeds:
                t = time.perf_counter()
                row = run(tier, family, level, seed)
                fh.write(json.dumps(row, default=str) + "\n")
                fh.flush()
                m = row["methods"]
                print(f"{tier} {family} {level} {seed}: " + "  ".join(
                    f"{k} {v.get('status', v.get('proves'))} {v.get('cost', '')}" for k, v in m.items())
                    + f"  ({time.perf_counter() - t:.1f}s)", flush=True)


if __name__ == "__main__":
    main()
