"""JSON CLI: validate static input or produce a complete planning artifact."""

import argparse
from dataclasses import replace
import json
from pathlib import Path

from bft_mas.domain import InputError, to_data
from bft_mas.interfaces.scenario import load_scenario


def positive(value):
    result = int(value)
    if result < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="bft-mas", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("validate", "plan"):
        sub = commands.add_parser(command)
        sub.add_argument("scenario", type=Path)
        sub.add_argument("--output", type=Path, help="also save the JSON result to this file")
        if command == "plan":
            sub.add_argument("--generation-limit", type=positive)
            sub.add_argument("--accept-feasible", action="store_true", default=None)
            sub.add_argument("--export-model", type=Path, help="write SCIP model (.lp or .cip)")
    args = parser.parse_args(argv)
    try:
        # Avoid overwriting the input or mixing a model file and a JSON artifact.
        paths = [args.scenario.resolve()]
        paths.extend(p.resolve() for p in (args.output, getattr(args, "export_model", None)) if p is not None)
        if len(paths) != len(set(paths)):
            raise InputError("paths", "scenario, JSON output, and model export paths must differ")
        snapshot = load_scenario(args.scenario)
        if args.command == "validate":
            result = {"planning_status": "VALID", "snapshot_id": snapshot.snapshot_id,
                      "tasks": len(snapshot.tasks), "agents": len(snapshot.agents)}
            code = 0
        else:
            changes = {key: getattr(args, key) for key in ("generation_limit", "accept_feasible") if getattr(args, key) is not None}
            if changes:
                snapshot = replace(snapshot, config=replace(snapshot.config, **changes))
            from bft_mas.bootstrap import plan_snapshot

            result = plan_snapshot(snapshot, str(args.export_model) if args.export_model else None)
            code = {"PLANNED": 0, "INFEASIBLE": 3, "GENERATION_LIMIT": 4,
                    "UNRESOLVED": 4, "ERROR": 5}[result.planning_status]
        encoded = json.dumps(to_data(result), indent=2, sort_keys=True, allow_nan=False) + "\n"
        if args.output:
            args.output.write_text(encoded)
    except InputError as exc:
        encoded = json.dumps({"planning_status": "INVALID_INPUT", "error": {"path": exc.path, "message": exc.message}}) + "\n"
        code = 2
    except OSError as exc:
        encoded = json.dumps({"planning_status": "ERROR", "error": str(exc)}) + "\n"
        code = 5
    print(encoded, end="")
    return code
