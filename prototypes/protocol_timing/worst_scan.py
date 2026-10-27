"""X28, part B: does the planner's worst-case time bound (DEC-99) hold when leaders crash at the worst moment?

sim_sweep.py's committees (one region, links of D_LINK ms, runs, checks and rankings of 500 ms, time limits at the
planner's minimums). The leaders of views 0 to K - 1 crash, each at a time taken from a grid (every STEP ms from 0
to the bound); with `wrong`, every leader that runs also gives a wrong output, so each CFT view needs its amendment
round before it can end. Prints, per setting, the number of runs, how many decided, the latest decision and the
crash times that gave it, and the planner's bound.

    timeout 300 conda run -n bft-mas python prototypes/protocol_timing/worst_scan.py MODE,F,D_LINK,K,STEP[,wrong] ...
"""

from copy import deepcopy
from itertools import product
import sys
import time

sys.path[:0] = ["src", "tests"]

from bft_mas.bootstrap import plan_snapshot                                   # noqa: E402
from bft_mas.interfaces.simulation import parse_simulation                    # noqa: E402
from bft_mas.simulation import run_plan                                       # noqa: E402

from sim_sweep import envelope, estimates                                     # noqa: E402


def scan(mode: str, f: int, d: int, k: int, step: int, wrong: bool):
    data = envelope(mode, f, d)
    sim = parse_simulation(data)
    plan = plan_snapshot(sim.planning).solver.plan
    first = run_plan(sim, plan)
    membership = first.memberships[0]
    order = membership.get("leaders") or membership.get("primaries")
    bound, _ = estimates(sim, tuple(membership["members"]), membership["leader"], mode)
    grid = range(0, bound + 1, step)
    lies = [{"id": f"wrong-{a}", "kind": "result", "task_id": "task-1", "agent_id": a,
             "messages": [{"output": '{"sum":99}'}]} for a in order[:k]] if wrong else []
    runs = decided = 0
    worst, at = -1, None
    for times in product(grid, repeat=k):
        run = deepcopy(data)
        run["simulation"]["faults"] = lies + [{"id": f"crash-{a}", "kind": "crash", "agent_id": a, "at_ms": t}
                                              for a, t in zip(order, times)]
        t = run_plan(parse_simulation(run), plan).tasks[0]
        runs += 1
        if t["decided_at_us"] is not None:
            decided += 1
            if t["decided_at_us"] > worst:
                worst, at = t["decided_at_us"], times
    return runs, decided, worst / 1000, at, bound


def main():
    for spec in sys.argv[1:]:
        parts = spec.split(",")
        mode, (f, d, k, step), wrong = parts[0], map(int, parts[1:5]), len(parts) > 5 and parts[5] == "wrong"
        start = time.perf_counter()
        runs, decided, worst, at, bound = scan(mode, f, d, k, step, wrong)
        print(f"{mode} f={f} link={d} crashed_leaders={k} step={step} wrong={int(wrong)}: {runs} runs, {decided} decided,"
              f" latest {worst} ms at crash times {at}, bound {bound} ms, {'HOLDS' if worst <= bound else 'EXCEEDED'}"
              f" ({time.perf_counter() - start:.0f} s)", flush=True)


if __name__ == "__main__":
    main()
