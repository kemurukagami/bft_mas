"""Run single-task batches, one after another: one BFT committee of the four agents per run.

  python orchestrate.py [--runs 20] [--first 0] [--protocol base|broadcast] [--bind 0.0.0.0] [--out out/orchestrator.json]

The client's decision is checked against the rule on the recorded rankings (common.recorded_decision)."""
import argparse
import asyncio
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import time

import common
from bft_mas.interfaces.deployment import load_deployment, load_key, parse_batch
from bft_mas.network.orchestrator import orchestrate
from bft_mas.optimization.scip import ScipSolver
from bft_mas.workloads import digest

HERE = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("--deployment", type=Path, default=HERE / "deployment.json")
ap.add_argument("--problems", type=Path, default=HERE / "problems.json")
ap.add_argument("--key", type=Path, default=HERE / "keys" / "orchestrator.key")
ap.add_argument("--bind")
ap.add_argument("--runs", type=int, default=1)
ap.add_argument("--first", type=int, default=0, help="index of the first problem; runs go on from there")
ap.add_argument("--gap", type=float, default=2.0, help="seconds between runs (at least 1: transport.DOWN_FOR_S)")
ap.add_argument("--deadline-ms", type=int, default=20_000)
ap.add_argument("--protocol", choices=("base", "broadcast"), default="base")
ap.add_argument("--output-wait-ms", type=int, default=5_000)
ap.add_argument("--ranking-wait-ms", type=int, default=5_000)
ap.add_argument("--view-timeout-ms", type=int, default=6_000)
ap.add_argument("--ranking-deadline-ms", type=int, default=5_000, help="broadcast: from each member's start")
ap.add_argument("--ranking-margin-ms", type=int, default=1_000, help="broadcast: two message delays and the start skew")
ap.add_argument("--out", type=Path, default=HERE / "out" / "orchestrator.json")
args = ap.parse_args()

problems = common.load_problems(args.problems)
common.register(problems)
deployment = load_deployment(args.deployment)
key = load_key(args.key, "orchestrator", deployment)
agents = sorted(p.partition(":")[2] for p in deployment.parties if p != "orchestrator")
profile = common.Profile()
profile.install()
T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)
stamp = lambda ms: (T0 + timedelta(milliseconds=ms)).isoformat().replace("+00:00", "Z")
HERE_ = {"latitude": 40.0, "longitude": -75.0}             # one region: the lowest agent ID is the primary


def batch(pid):
    payload = {"problem": pid}
    rank = {"output_wait_ms": args.output_wait_ms, "ranking_wait_ms": args.ranking_wait_ms,
            "view_timeout_ms": args.view_timeout_ms}
    if args.protocol == "broadcast":
        rank["broadcast"] = {"ranking_deadline_ms": args.ranking_deadline_ms, "ranking_margin_ms": args.ranking_margin_ms}
    return parse_batch({
        "batch_schema_version": 1,
        "planning": {
            "schema_version": 4, "planning_time": stamp(0), "skills": ["answer"],
            "network": {"regions": [{"name": "one", "location": HERE_}], "orchestrator_location": HERE_,
                        "links": [{"between": ["one", "one"], "message_price": 1, "latency_ms": 1}]},
            "agents": [{"agent_id": a, "version": 1, "skills": ["answer"], "capacity_slots": 1, "available_slots": 1,
                        "modes": ["bft"], "executors": [common.EXECUTOR], "result_policies": ["exact-output-v1"],
                        "location": HERE_, "public_identity": a, "available": True, "last_heartbeat": stamp(0)}
                       for a in agents],
            "tasks": [{"task_id": f"task-{pid}", "version": 1, "required_skills": ["answer"], "input_ref": f"artifact:{pid}",
                       "input_digest": digest(payload), "budget": 100_000, "deadline_at": stamp(args.deadline_ms),
                       "allowed_modes": ["bft"], "fault_tolerance": 1, "executor": common.EXECUTOR,
                       "result_policy": "exact-output-v1", "client_location": HERE_}],
            "quotes": [{"task_id": f"task-{pid}", "agent_id": a, "version": 1, "compute_cost": 1, "execution_ms": 1,
                        "ranking_ms": 1, "ranking_cost": 1, "expires_at": stamp(3_600_000)} for a in agents],
            "config": {"credit_unit": "credit", "setup_ms": 0, "agreement_ms": {"bft": {"1": 0}},
                       "bound_provenance": "assumed"}},
        "inputs": {f"artifact:{pid}": payload},
        "runtime": {"agreement_backend": "rank-pbft-net-v1", "stop_grace_ms": 500, "rank_pbft": rank}})


order, rows = list(problems), []
for i in range(args.runs):
    pid = order[(args.first + i) % len(order)]
    if i:
        time.sleep(max(1.0, args.gap))
    result = asyncio.run(orchestrate(batch(pid), deployment, key, ScipSolver(), host=args.bind))
    row = {"pid": pid, "run_status": result.run_status, "reason": result.reason, "dispatch": result.dispatch}
    if result.tasks and result.memberships:
        task, (best, scores) = result.tasks[0], common.recorded_decision(problems[pid])
        decided = task["committed"] and task["committed"]["digest"]
        row.update(attempt=task["attempt_id"], state=task["state"], task_reason=task["reason"], primary=result.memberships[0]["leader"],
                   latency_ms=task["observed_latency_us"] and task["observed_latency_us"] / 1000, decided=decided,
                   expected=sorted(best), tie=len(best) > 1, matches_rule=decided in best,
                   answer_correct=task["harness"]["correct"], evidence=task["evidence"], journal=result.journal)
    rows.append(row)
    print(json.dumps({k: row.get(k) for k in ("pid", "run_status", "reason", "primary", "latency_ms", "matches_rule",
                                             "tie", "answer_correct", "task_reason")}
                     | ({"recheck": row["dispatch"]["recheck_reasons"]} if row["dispatch"]["recheck_reasons"] else {})), flush=True)
args.out.parent.mkdir(parents=True, exist_ok=True)
args.out.write_text(json.dumps({"party": "orchestrator", "protocol": args.protocol, "agents": agents, "runs": rows,
                                "messages": profile.messages,
                                "timings": {a: profile.table(a) for a in profile.by_attempt if a}}) + "\n")
print("record:", args.out)
