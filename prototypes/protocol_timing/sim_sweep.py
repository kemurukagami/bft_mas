"""X28, part A: time to a decision of the two protocols in the simulator (`protocols-sim-v1`, DECISIONS DEC-97 to DEC-99).

One task per run, sum-int-v1, a committee of exactly n agents (CFT n = 2f + 1, BFT n = 3f + 1), so the planner must
take every agent; the leader is a1. Every party sits in one region whose links take D_LINK ms each way, so the
orchestrator, the client and every member are one hop apart. A run takes RUN_MS, and a check and a ranking take as
long (DEC-99 prices them as a run). Each run's time limits are the planner's minimums for that committee (DEC-99 (4)),
so the plan's time bound must hold. Faults are scripted per case:

  normal          no faults
  wrong_leader    the leader's run gives a wrong sum (CFT: the amendment round; BFT: ranked last)
  crash_leader    the leader crashes at 100 ms, during its run
  crash_leaders   the leaders of views 0 to f - 1 crash at 100 ms (the most changes of leader the bound allows)
  crash_others    f members that are not the first leader crash at 100 ms
  silent_leaders  BFT only: the primaries of views 0 to f - 1 never propose but otherwise take part

Prints one CSV row per run (and writes it to OUT.csv): the decision time, how and in which view the answer came,
model calls, protocol messages, and the planner's two estimates for the same committee: its worst-case bound under
`protocols-v1` and its normal-case estimate under `textbook-v1` (Paxos, PBFT), both without processing time
(`agreement_ms` is 0 here; the simulator does not model it).

    timeout 300 conda run -n bft-mas python prototypes/protocol_timing/sim_sweep.py OUT.csv [F,...] [D_LINK,...]
"""

import csv
from collections import Counter
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import sys
import time

sys.path[:0] = ["src", "tests"]

from bft_mas.bootstrap import plan_snapshot                                   # noqa: E402
from bft_mas.domain import Mode                                               # noqa: E402
from bft_mas.estimators import ProtocolEstimators                             # noqa: E402
from bft_mas.interfaces.simulation import parse_simulation                    # noqa: E402
from bft_mas.simulation import run_plan                                       # noqa: E402

RUN_MS = 500
SETUP_MS = 10
EXAMPLE = Path("examples/simulation/cft_par_f1.json")
CASES = ("normal", "wrong_leader", "crash_leader", "crash_leaders", "crash_others", "silent_leaders")
PROTOCOL = {"cft": ("ballot", "verdict", "version", "rank_request", "ranking", "store", "ack", "decided", "takeover"),
            "bft": ("output", "ranking", "pre_prepare", "prepare", "commit", "view_change", "new_view")}
COLUMNS = ("mode", "f", "n", "link_ms", "case", "state", "decided_ms", "view", "how", "runs", "checks", "rankings",
           "protocol_messages", "bound_ms", "textbook_ms", "timers")


def limits(mode: str, d: int) -> dict:
    """DEC-99 (4)'s minimums for a committee in one region: the leader's radius R = d, any two members D <= 2R, the
    slowest dispatch lat(o, L) + R and the slowest reply lat(L, c) + R."""
    radius, pair, dispatch = d, 2 * d, 2 * d
    if mode == "cft":
        return {"leader_wait_ms": RUN_MS + 2 * pair, "ballot_wait_ms": RUN_MS + 2 * pair,
                "ranking_wait_ms": RUN_MS + 2 * pair, "store_wait_ms": 2 * pair}
    ranking_wait = dispatch + RUN_MS + pair + RUN_MS + radius
    return {"output_wait_ms": RUN_MS + pair, "ranking_wait_ms": ranking_wait,
            "view_timeout_ms": ranking_wait + 2 * radius + 2 * pair}


def envelope(mode: str, f: int, d: int) -> dict:
    data = json.loads(EXAMPLE.read_text())
    planning = data["planning"]
    n = 2 * f + 1 if mode == "cft" else 3 * f + 1
    east = {"latitude": 40.0, "longitude": -75.0}
    planning["network"] = {"regions": [{"name": "east", "location": east}],
                           "orchestrator_location": {"latitude": 40.01, "longitude": -75.02},
                           "links": [{"between": ["east", "east"], "message_price": 1, "latency_ms": d}]}
    base, quote = planning["agents"][0], planning["quotes"][0]
    planning["agents"], planning["quotes"] = [], []
    for i in range(1, n + 1):
        agent = deepcopy(base)
        agent.update(agent_id=f"a{i}", public_identity=f"agent-key-{i}",
                     location={"latitude": 40.0, "longitude": -75.0 - 0.001 * i})
        planning["agents"].append(agent)
        planning["quotes"].append({**quote, "agent_id": f"a{i}", "execution_ms": RUN_MS})
    planning["tasks"][0].update(allowed_modes=[mode], fault_tolerance=f, budget=1_000_000,
                                deadline_at="2026-09-28T12:00:59Z")
    planning["config"].update(setup_ms=SETUP_MS, cost_model="protocols-v1",
                              agreement_ms={"direct": {"0": 0}, "cft": {str(g): 0 for g in range(4)},
                                            "bft": {str(g): 0 for g in range(4)}})
    simulation = data["simulation"]
    simulation["agreement_backend"] = "protocols-sim-v1"
    timers = limits(mode, d)
    simulation["rank_pbft"] = {"ranking_ms": RUN_MS, **(timers if mode == "bft" else limits("bft", d))}
    simulation["propose_amend_rate"] = {"check_ms": RUN_MS, "ranking_ms": RUN_MS,
                                        **(timers if mode == "cft" else limits("cft", d))}
    return data


def faults(case: str, mode: str, f: int, order: list[str]) -> list | None:
    crash = lambda a: {"id": f"crash-{a}", "kind": "crash", "agent_id": a, "at_ms": 100}            # noqa: E731
    if case == "normal":
        return []
    if case == "wrong_leader":
        return [{"id": "wrong", "kind": "result", "task_id": "task-1", "agent_id": order[0],
                 "messages": [{"output": '{"sum":99}'}]}]
    if case == "crash_leader":
        return [crash(order[0])]
    if case == "crash_leaders":
        return [crash(a) for a in order[:f]]
    if case == "crash_others":
        return [crash(a) for a in order[-f:]]
    if case == "silent_leaders" and mode == "bft":
        return [{"id": f"silent-{a}", "kind": "byzantine", "task_id": "task-1", "agent_id": a, "silent_primary": True}
                for a in order[:f]]
    return None


def estimates(sim, members, leader, mode):
    snapshot = sim.planning
    task = snapshot.tasks[0]
    bound = ProtocolEstimators(snapshot).estimate(task, members, Mode(mode), leader)
    textbook = replace(snapshot, config=replace(snapshot.config, cost_model="textbook-v1"))
    plain = ProtocolEstimators(textbook).estimate(task, members, Mode(mode), leader)
    return bound.latency_ms, plain.latency_ms


def rows(mode: str, f: int, d: int):
    data = envelope(mode, f, d)
    sim = parse_simulation(data)
    result = plan_snapshot(sim.planning)
    assert result.accepted, (result.planning_status, result.reason)
    plan = result.solver.plan
    first = run_plan(sim, plan)
    membership = first.memberships[0]
    order = membership.get("leaders") or membership.get("primaries")
    members, leader = tuple(membership["members"]), membership["leader"]
    bound, textbook = estimates(sim, members, leader, mode)
    timers = data["simulation"]["propose_amend_rate" if mode == "cft" else "rank_pbft"]
    for case in CASES:
        scripted = faults(case, mode, f, order)
        if scripted is None:
            continue
        run = deepcopy(data)
        run["simulation"]["faults"] = scripted
        out = run_plan(parse_simulation(run), plan)
        t = out.tasks[0]
        events = Counter(e["event"] for e in out.journal)
        sent = out.metrics["messages"]["sent"]
        protocol = t["evidence"].get("protocol", {})
        answer = protocol.get("answer") or {}
        views = [m["decided"]["view"] for m in protocol.get("members", {}).values() if m.get("decided")]
        yield {"mode": mode, "f": f, "n": len(members), "link_ms": d, "case": case, "state": t["state"],
               "decided_ms": t["decided_at_us"] / 1000 if t["decided_at_us"] is not None else "",
               "view": answer.get("view", min(views, default="")), "how": answer.get("how", ""),
               "runs": events["work_started"], "checks": events["checked"],
               "rankings": events["ranked"], "protocol_messages": sum(sent.get(k, 0) for k in PROTOCOL[mode]),
               "bound_ms": bound, "textbook_ms": textbook,
               "timers": " ".join(f"{k.removesuffix('_ms')}={v}" for k, v in timers.items() if k.endswith("wait_ms")
                                  or k == "view_timeout_ms")}


def main():
    out = Path(sys.argv[1])
    fs = [int(x) for x in sys.argv[2].split(",")] if len(sys.argv) > 2 else [1, 2, 3]
    links = [int(x) for x in sys.argv[3].split(",")] if len(sys.argv) > 3 else [2, 20, 50]
    start = time.perf_counter()
    with out.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, COLUMNS)
        writer.writeheader()
        for mode in ("cft", "bft"):
            for f in fs:
                for d in links:
                    for row in rows(mode, f, d):
                        writer.writerow(row)
                        print(",".join(str(row[c]) for c in COLUMNS[:-1]), flush=True)
    print(f"# {time.perf_counter() - start:.1f} s", file=sys.stderr)


if __name__ == "__main__":
    main()
