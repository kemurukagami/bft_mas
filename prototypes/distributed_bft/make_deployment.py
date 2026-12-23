"""deployment.json from the parties' registration lines (one per line in the file): four agents and the orchestrator.

  python make_deployment.py parties.csv [--out deployment.json]
"""
import argparse
import json
from pathlib import Path

from bft_mas.interfaces.deployment import parse_deployment

HERE = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("parties", type=Path)
ap.add_argument("--out", type=Path, default=HERE / "deployment.json")
args = ap.parse_args()
doc = {"deployment_schema_version": 1, "orchestrator": None, "agents": []}
for line in args.parties.read_text().splitlines():
    if not line.strip() or line.startswith("#"):
        continue
    name, host, port, key = (x.strip() for x in line.split(","))
    end = {"host": host, "port": int(port), "public_key": key}
    if name == "orchestrator":
        doc["orchestrator"] = end
    else:
        doc["agents"].append({"agent_id": name, **end})
assert doc["orchestrator"] and len(doc["agents"]) == 4, "expected one orchestrator and four agents"
parse_deployment(doc)
doc["agents"].sort(key=lambda a: a["agent_id"])
args.out.write_text(json.dumps(doc, indent=2) + "\n")
print(args.out, "| seats and primary order:", " ".join(a["agent_id"] for a in doc["agents"]))
