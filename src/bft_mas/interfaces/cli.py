"""JSON CLI: validate static input, produce a complete planning artifact, simulate a batch,
regenerate quotes from a node catalog, or derive regions from the parties' locations."""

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


def simulate(args) -> int:
    """`simulate`: same output conventions as `plan`, with `run_status` as the status key."""
    try:
        if args.output is not None and args.output.resolve() == args.simulation.resolve():
            raise InputError("paths", "simulation input and JSON output paths must differ")
        from bft_mas.interfaces.simulation import load_simulation

        sim = load_simulation(args.simulation)
        from bft_mas.bootstrap import simulate_input
        from bft_mas.simulation import exit_code

        result = simulate_input(sim)
        code = exit_code(result)
        encoded = json.dumps(to_data(result), indent=2, sort_keys=True, allow_nan=False) + "\n"
        if args.output:
            args.output.write_text(encoded)
    except InputError as exc:
        encoded = json.dumps({"run_status": "INVALID_INPUT", "error": {"path": exc.path, "message": exc.message}}) + "\n"
        code = 2
    except OSError as exc:
        encoded = json.dumps({"run_status": "ERROR", "error": str(exc)}) + "\n"
        code = 5
    print(encoded, end="")
    return code


def quote(args) -> int:
    """`quote`: write quotes derived from a node catalog into a scenario or envelope."""
    try:
        paths = [args.input.resolve(), args.catalog.resolve()] + ([args.output.resolve()] if args.output else [])
        if len(paths) != len(set(paths)):
            raise InputError("paths", "input, catalog, and output paths must differ")
        from bft_mas.interfaces.catalog import apply_catalog, load_catalog
        from bft_mas.interfaces.scenario import read_json

        catalog = load_catalog(args.catalog)
        document, report = apply_catalog(read_json(args.input), catalog)
        if args.output:
            args.output.write_text(json.dumps(document, indent=2) + "\n")
        encoded = json.dumps({"quote_status": "QUOTED", "report": report,
                              "document": None if args.output else document}, indent=2, sort_keys=True) + "\n"
        code = 0
    except InputError as exc:
        encoded = json.dumps({"quote_status": "INVALID_INPUT", "error": {"path": exc.path, "message": exc.message}}) + "\n"
        code = 2
    except OSError as exc:
        encoded = json.dumps({"quote_status": "ERROR", "error": str(exc)}) + "\n"
        code = 5
    print(encoded, end="")
    return code


def regions(args) -> int:
    """`regions`: replace a scenario's or envelope's regions and links with ones derived by clustering."""
    try:
        if args.output is not None and args.output.resolve() == args.input.resolve():
            raise InputError("paths", "input and output paths must differ")
        from bft_mas.interfaces.regions import apply_regions, region_settings
        from bft_mas.interfaces.scenario import read_json

        settings = region_settings(args.max_width_km, args.latency_base_ms, args.latency_ms_per_100km,
                                   args.price_base, args.price_per_1000km, args.max_regions)
        document, report = apply_regions(read_json(args.input), settings)
        if args.output:
            args.output.write_text(json.dumps(document, indent=2) + "\n")
        encoded = json.dumps({"regions_status": "DERIVED", "report": report,
                              "document": None if args.output else document}, indent=2, sort_keys=True) + "\n"
        code = 0
    except InputError as exc:
        encoded = json.dumps({"regions_status": "INVALID_INPUT", "error": {"path": exc.path, "message": exc.message}}) + "\n"
        code = 2
    except OSError as exc:
        encoded = json.dumps({"regions_status": "ERROR", "error": str(exc)}) + "\n"
        code = 5
    print(encoded, end="")
    return code


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="bft-mas", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    sub = commands.add_parser("regions", help="derive regions and the link table by clustering the parties' locations")
    sub.add_argument("input", type=Path, help="a planning scenario or a simulation envelope")
    sub.add_argument("--max-width-km", type=float, required=True,
                     help="no two locations of a cluster are farther apart than this")
    sub.add_argument("--latency-base-ms", type=int, default=2)
    sub.add_argument("--latency-ms-per-100km", type=float, default=1)
    sub.add_argument("--price-base", type=int, default=1)
    sub.add_argument("--price-per-1000km", type=float, default=1)
    sub.add_argument("--max-regions", type=int, default=100)
    sub.add_argument("--output", type=Path, help="save the resulting document here (otherwise it is printed)")
    sub = commands.add_parser("quote", help="regenerate quotes from a node catalog of latency profiles and prices")
    sub.add_argument("input", type=Path, help="a planning scenario or a simulation envelope")
    sub.add_argument("catalog", type=Path)
    sub.add_argument("--output", type=Path, help="save the quoted document here (otherwise it is printed)")
    sub = commands.add_parser("simulate", help="plan and execute one batch in virtual time")
    sub.add_argument("simulation", type=Path)
    sub.add_argument("--output", type=Path, help="also save the JSON result to this file")
    for command in ("validate", "plan"):
        sub = commands.add_parser(command)
        sub.add_argument("scenario", type=Path)
        sub.add_argument("--output", type=Path, help="also save the JSON result to this file")
        if command == "plan":
            sub.add_argument("--generation-limit", type=positive)
            sub.add_argument("--search", choices=("auto", "exact", "bounded"),
                             help="exact enumeration, the bounded search, or exact up to the generation limit")
            sub.add_argument("--accept-feasible", action="store_true", default=None)
            sub.add_argument("--export-model", type=Path, help="write SCIP model (.lp or .cip)")
    args = parser.parse_args(argv)
    if args.command == "simulate":
        return simulate(args)
    if args.command == "quote":
        return quote(args)
    if args.command == "regions":
        return regions(args)
    try:
        # Avoid overwriting the input or mixing a model file and a JSON artifact.
        paths = [args.scenario.resolve()]
        paths.extend(p.resolve() for p in (args.output, getattr(args, "export_model", None)) if p is not None)
        if len(paths) != len(set(paths)):
            raise InputError("paths", "scenario, JSON output, and model export paths must differ")
        snapshot = load_scenario(args.scenario)
        if args.command == "validate":
            result = {"planning_status": "VALID", "snapshot_id": snapshot.snapshot_id,
                      "tasks": len(snapshot.tasks), "agents": len(snapshot.agents),
                      "regions": len(snapshot.network.regions)}
            code = 0
        else:
            changes = {key: getattr(args, key) for key in ("generation_limit", "accept_feasible", "search") if getattr(args, key) is not None}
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
