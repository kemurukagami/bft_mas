"""One member. Serves until SIGINT or SIGTERM, then writes its record (journal, messages, timings) to --out.

  python node.py a1 [--bind 0.0.0.0] [--model-time] [--behavior liar.json] [--out out/a1.json]
"""
import argparse
import asyncio
import json
from pathlib import Path
import signal
import time

import common
from bft_mas.interfaces.deployment import load_behavior, load_deployment, load_key
from bft_mas.network.node import Node
from bft_mas.network.records import agent_party

HERE = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("agent")
ap.add_argument("--deployment", type=Path, default=HERE / "deployment.json")
ap.add_argument("--problems", type=Path, default=HERE / "problems.json")
ap.add_argument("--key", type=Path)
ap.add_argument("--bind", help="listen here instead of the deployment's host (NAT, cloud public IPs)")
ap.add_argument("--model-time", action="store_true", help="wait modeled times before answering and ranking: each call's recorded token counts on E1's published H100 profile")
ap.add_argument("--behavior", type=Path, help="scripted lies (a simulation byzantine fault's fields)")
ap.add_argument("--out", type=Path)
args = ap.parse_args()

problems = common.load_problems(args.problems)
common.register(problems)
deployment = load_deployment(args.deployment)
party = agent_party(args.agent)
key = load_key(args.key or HERE / "keys" / f"{args.agent}.key", party, deployment)
seat = sorted(p for p in deployment.parties if p != "orchestrator").index(party)
behavior = load_behavior(args.behavior, args.agent, deployment) if args.behavior else None
profile = common.Profile()
profile.install()
journal = []


def sink(entry):
    journal.append({"wall_ns": time.time_ns(), **entry})


async def serve():
    node = Node(args.agent, key, deployment, common.ReplayAdapter(problems, seat, args.model_time), behavior, sink)
    port = await node.start(host=args.bind)
    print(json.dumps({"node_status": "LISTENING", "agent": args.agent, "seat": seat, "port": port,
                      "behavior": bool(behavior)}), flush=True)
    stop, loop = asyncio.Event(), asyncio.get_running_loop()
    for name in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(name, stop.set)
    await stop.wait()
    await node.stop()
    return node.transport

tr = asyncio.run(serve())
out = args.out or HERE / "out" / f"{args.agent}.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps({"party": party, "seat": seat, "journal": journal, "messages": profile.messages,
                           "timings": {a: profile.table(a) for a in profile.by_attempt if a},
                           "rejected": dict(tr.rejected), "dropped": dict(tr.counts["dropped"]),
                           "errors": list(tr.errors)}) + "\n")
print(json.dumps({"node_status": "STOPPED", "record": str(out), "rejected": dict(tr.rejected),
                  "dropped": dict(tr.counts["dropped"]), "errors": list(tr.errors)}))
