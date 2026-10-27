"""X28, part C: time to a decision of the two protocols in the networked runtime (`protocols-net-v1`), on one machine.

Real processes: one `bft-mas node` per agent and one `bft-mas orchestrate` per run, exchanging Ed25519-signed
messages over local TCP, with the reference adapter. One task per run, a committee of exactly n agents (CFT
n = 2f + 1, BFT n = 3f + 1). With RUN_MS > 0 every run, check and ranking waits RUN_MS (`--emulate-quotes`,
`--check-ms`, `--ranking-ms`), so a decision cannot come before two of them; with RUN_MS = 0 they take no time and
the decision time is the protocol's own cost: signing, verifying, sending, and the processes' work. The time limits
are generous (a second beyond each step), so in these fault-free runs no limit should end a wait.

Runs on the same nodes start 2 s apart. A node's late messages to the last run's orchestrator, which has exited,
fail to connect, and its transport then drops every message to the orchestrator for 0.5 s (`DOWN_FOR_S`); a run
started within that time loses its replies or completions (there is no retransmission).

Prints and appends one CSV row per run: the time from dispatch to decision (`observed_latency_us`), the run's
status, the view and how the answer came, and the protocol messages the nodes sent.

    timeout 300 conda run -n bft-mas python prototypes/protocol_timing/net_timing.py OUT.csv MODE,F,RUN_MS,REPEATS ...
"""

import csv
from copy import deepcopy
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]

from bft_mas.interfaces.deployment import write_key                         # noqa: E402
from online import deployment_document, new_keys                            # noqa: E402

COLUMNS = ("mode", "f", "n", "run_ms", "repeat", "run_status", "decided_ms", "view", "how", "protocol_messages",
           "orchestrate_wall_s")
PROTOCOL = {"cft": ("ballot", "verdict", "version", "rank_request", "ranking", "store", "ack", "decided", "takeover"),
            "bft": ("output", "ranking", "pre_prepare", "prepare", "commit", "view_change", "new_view")}
ENV = {**os.environ, "PYTHONPATH": str(ROOT / "src")}         # the nodes import this tree's package


def batch_document(mode: str, f: int, run_ms: int) -> dict:
    data = json.loads((ROOT / "examples" / "online" / "cft_par_f1.json").read_text())
    planning = data["planning"]
    n = 2 * f + 1 if mode == "cft" else 3 * f + 1
    base, quote = planning["agents"][0], planning["quotes"][0]
    planning["agents"], planning["quotes"] = [], []
    for i in range(1, n + 1):
        agent = deepcopy(base)
        agent.update(agent_id=f"a{i}", public_identity=f"agent-key-{i}",
                     location={"latitude": 40.0, "longitude": -75.0 - 0.001 * i})
        planning["agents"].append(agent)
        planning["quotes"].append({**quote, "agent_id": f"a{i}", "execution_ms": max(run_ms, 1)})
    start = datetime.fromisoformat(planning["planning_time"].replace("Z", "+00:00"))
    planning["tasks"][0].update(allowed_modes=[mode], fault_tolerance=f, budget=1_000_000,
                                deadline_at=(start + timedelta(seconds=30)).isoformat().replace("+00:00", "Z"))
    planning["config"]["agreement_ms"] = {"direct": {"0": 0}, "cft": {str(g): 0 for g in range(4)},
                                          "bft": {str(g): 0 for g in range(4)}}
    step = run_ms + 1000
    data["runtime"] = {"agreement_backend": "protocols-net-v1", "stop_grace_ms": 1000,
                       "rank_pbft": {"output_wait_ms": step, "ranking_wait_ms": 1000, "view_timeout_ms": 2 * step},
                       "propose_amend_rate": {"leader_wait_ms": step, "ballot_wait_ms": step, "ranking_wait_ms": step,
                                              "store_wait_ms": 1000}}
    return data


def measure(mode: str, f: int, run_ms: int, repeats: int, work: Path):
    data = batch_document(mode, f, run_ms)
    agents = [a["agent_id"] for a in data["planning"]["agents"]]
    keys = new_keys(agents)
    (work / "deployment.json").write_text(json.dumps(deployment_document(keys)))
    for party, key in keys.items():
        write_key(work / f"{party.replace(':', '-')}.key", party, key)
    (work / "batch.json").write_text(json.dumps(data))
    adapter = (["--emulate-quotes", "--check-ms", str(run_ms), "--ranking-ms", str(run_ms)] if run_ms else [])
    nodes = []
    try:
        for agent in agents:
            nodes.append(subprocess.Popen(
                [sys.executable, "-m", "bft_mas", "node", "--deployment", str(work / "deployment.json"),
                 "--agent", agent, "--key", str(work / f"agent-{agent}.key"), *adapter],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=ENV))
        for process in nodes:
            assert json.loads(process.stdout.readline())["node_status"] == "LISTENING"
        for repeat in range(1, repeats + 1):
            time.sleep(2)
            output = work / f"run-{repeat}.json"
            began = time.perf_counter()
            done = subprocess.run([sys.executable, "-m", "bft_mas", "orchestrate", str(work / "batch.json"),
                                   "--deployment", str(work / "deployment.json"), "--key", str(work / "orchestrator.key"),
                                   "--output", str(output)], capture_output=True, text=True, timeout=120, env=ENV)
            wall = time.perf_counter() - began
            result = json.loads(output.read_text()) if output.exists() else {"run_status": f"EXIT {done.returncode}"}
            task = (result.get("tasks") or [{}])[0]
            protocol = (task.get("evidence") or {}).get("protocol") or {}
            answer = protocol.get("answer") or {}
            views = [m["decided"]["view"] for m in (protocol.get("members") or {}).values() if m.get("decided")]
            latency = task.get("observed_latency_us")
            yield {"mode": mode, "f": f, "n": len(agents), "run_ms": run_ms, "repeat": repeat,
                   "run_status": result["run_status"], "decided_ms": "" if latency is None else latency / 1000,
                   "view": answer.get("view", min(views, default="")), "how": answer.get("how", ""),
                   "protocol_messages": "", "orchestrate_wall_s": round(wall, 2)}
    finally:
        for process in nodes:
            process.send_signal(signal.SIGINT)
    summaries = [json.loads(process.communicate(timeout=20)[0]) for process in nodes]
    errors = [e for s in summaries for e in s.get("handler_errors", [])]
    sent = sum(s["messages"]["sent"].get(k, 0) for s in summaries for k in PROTOCOL[mode])
    yield {"mode": mode, "f": f, "n": len(agents), "run_ms": run_ms, "repeat": "all",
           "run_status": "NODE_ERRORS" if errors else "NODES_OK", "decided_ms": "", "view": "", "how": "",
           "protocol_messages": sent, "orchestrate_wall_s": ""}


def main():
    out = Path(sys.argv[1])
    new = not out.exists()
    with out.open("a", newline="") as handle:
        writer = csv.DictWriter(handle, COLUMNS)
        if new:
            writer.writeheader()
        for spec in sys.argv[2:]:
            mode, f, run_ms, repeats = spec.split(",")
            with tempfile.TemporaryDirectory() as work:
                for row in measure(mode, int(f), int(run_ms), int(repeats), Path(work)):
                    writer.writerow(row)
                    handle.flush()
                    print(",".join(str(row[c]) for c in COLUMNS), flush=True)


if __name__ == "__main__":
    main()
