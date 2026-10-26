"""JSON CLI: validate static input, produce a complete planning artifact, simulate a batch,
regenerate quotes from a node catalog, derive regions from the parties' locations, or run a batch
over the network (keys, a deployment, agent nodes, and the orchestrator)."""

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


def _emit(document: dict, code: int) -> int:
    print(json.dumps(document, indent=2, sort_keys=True) + "\n", end="")
    return code


def keygen(args) -> int:
    """`keygen`: a new Ed25519 key for one party, in a file only its owner can read."""
    try:
        from bft_mas.interfaces.deployment import write_key
        from bft_mas.network.crypto import PrivateKey

        if args.party != "orchestrator" and not (args.party.startswith("agent:") and args.party[6:].strip()):
            raise InputError("party", "expected orchestrator or agent:<agent_id>")
        key = PrivateKey.generate()
        write_key(args.out, args.party, key)
        return _emit({"keygen_status": "CREATED", "party": args.party, "public_key": key.public_hex,
                      "path": str(args.out)}, 0)
    except FileExistsError:
        return _emit({"keygen_status": "INVALID_INPUT", "error": {"path": "out", "message": f"{args.out} already exists"}}, 2)
    except InputError as exc:
        return _emit({"keygen_status": "INVALID_INPUT", "error": {"path": exc.path, "message": exc.message}}, 2)
    except OSError as exc:
        return _emit({"keygen_status": "ERROR", "error": str(exc)}, 5)


def local_deployment(args) -> int:
    """`local-deployment`: keys and a deployment for running every party on one host."""
    try:
        from bft_mas.interfaces.deployment import agent_ids, local_deployment as write_deployment
        from bft_mas.interfaces.scenario import read_json

        report = write_deployment(agent_ids(read_json(args.input)), args.dir, args.host, args.base_port)
        return _emit({"deployment_status": "CREATED", **report}, 0)
    except InputError as exc:
        return _emit({"deployment_status": "INVALID_INPUT", "error": {"path": exc.path, "message": exc.message}}, 2)
    except OSError as exc:
        return _emit({"deployment_status": "ERROR", "error": str(exc)}, 5)


def node(args) -> int:
    """`node`: serve one agent until interrupted. Prints a LISTENING line, then a STOPPED summary."""
    import asyncio
    import signal

    try:
        from bft_mas.interfaces.deployment import load_behavior, load_deployment, load_key
        from bft_mas.network.adapters import ReferenceAdapter
        from bft_mas.network.node import Node
        from bft_mas.network.records import agent_party

        deployment = load_deployment(args.deployment)
        party = agent_party(args.agent)
        if party not in deployment.parties:
            raise InputError("agent", f"{args.agent} is not in the deployment")
        key = load_key(args.key, party, deployment)
        behavior = load_behavior(args.behavior, args.agent, deployment) if args.behavior else None
        adapter = ReferenceAdapter(emulate_quotes=args.emulate_quotes, ranking_ms=args.ranking_ms, check_ms=args.check_ms)
        journal = open(args.journal, "a") if args.journal else None
    except InputError as exc:
        return _emit({"node_status": "INVALID_INPUT", "error": {"path": exc.path, "message": exc.message}}, 2)
    except OSError as exc:
        return _emit({"node_status": "ERROR", "error": str(exc)}, 5)

    def sink(entry):
        journal.write(json.dumps(entry, sort_keys=True) + "\n")
        journal.flush()

    async def serve():
        server = Node(args.agent, key, deployment, adapter, behavior, sink if journal else None)
        port = await server.start()
        endpoint = deployment.parties[party]
        print(json.dumps({"node_status": "LISTENING", "agent_id": args.agent, "host": endpoint.host, "port": port}),
              flush=True)
        stop = asyncio.Event()
        loop = asyncio.get_running_loop()
        for name in ("SIGINT", "SIGTERM"):
            try:
                loop.add_signal_handler(getattr(signal, name), stop.set)
            except (NotImplementedError, AttributeError):
                pass
        await stop.wait()
        await server.stop()
        t = server.transport
        return {"node_status": "STOPPED", "agent_id": args.agent,
                "messages": {kind: dict(sorted(c.items())) for kind, c in t.counts.items()},
                "rejected_envelopes": dict(sorted(t.rejected.items())), "handler_errors": list(t.errors)}

    try:
        return _emit(asyncio.run(serve()), 0)
    except OSError as exc:
        return _emit({"node_status": "ERROR", "error": str(exc)}, 5)
    finally:
        if journal:
            journal.close()


def orchestrate(args) -> int:
    """`orchestrate`: plan a batch, run it on the deployment's nodes, and print the run report."""
    try:
        if args.output is not None and args.output.resolve() == args.batch.resolve():
            raise InputError("paths", "batch input and JSON output paths must differ")
        from bft_mas.interfaces.deployment import load_batch, load_deployment, load_key
        from bft_mas.network.orchestrator import exit_code

        batch = load_batch(args.batch)
        deployment = load_deployment(args.deployment)
        key = load_key(args.key, "orchestrator", deployment)
        journal = open(args.journal, "a") if args.journal else None
        try:
            from bft_mas.bootstrap import orchestrate_batch

            sink = (lambda entry: (journal.write(json.dumps(entry, sort_keys=True) + "\n"), journal.flush())) if journal else None
            result = orchestrate_batch(batch, deployment, key, sink=sink)
        finally:
            if journal:
                journal.close()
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
    sub = commands.add_parser("keygen", help="create an Ed25519 key file for one party of a deployment")
    sub.add_argument("party", help="orchestrator or agent:<agent_id>")
    sub.add_argument("--out", type=Path, required=True, help="the new key file (never overwritten)")
    sub = commands.add_parser("local-deployment", help="keys and a deployment that run every party on one host")
    sub.add_argument("input", type=Path, help="a batch, a simulation envelope, or a planning scenario")
    sub.add_argument("--dir", type=Path, required=True)
    sub.add_argument("--host", default="127.0.0.1")
    sub.add_argument("--base-port", type=positive, default=7400, help="the orchestrator's port; agents follow")
    sub = commands.add_parser("node", help="serve one agent's tasks over the network until interrupted")
    sub.add_argument("--deployment", type=Path, required=True)
    sub.add_argument("--agent", required=True, help="the agent ID this node serves")
    sub.add_argument("--key", type=Path, required=True, help="the agent's key file")
    sub.add_argument("--adapter", choices=("reference",), default="reference")
    sub.add_argument("--emulate-quotes", action="store_true", help="reference adapter: take each task's quoted time")
    sub.add_argument("--ranking-ms", type=int, default=0, help="reference adapter: time of each ranking run")
    sub.add_argument("--check-ms", type=int, default=0, help="reference adapter: time of each CFT check")
    sub.add_argument("--behavior", type=Path, help="tests only: scripted lies (byzantine fault fields)")
    sub.add_argument("--journal", type=Path, help="append the node's journal here as JSON lines")
    sub = commands.add_parser("orchestrate", help="plan a batch and run it on the deployment's nodes")
    sub.add_argument("batch", type=Path)
    sub.add_argument("--deployment", type=Path, required=True)
    sub.add_argument("--key", type=Path, required=True, help="the orchestrator's key file")
    sub.add_argument("--output", type=Path, help="also save the JSON result to this file")
    sub.add_argument("--journal", type=Path, help="append the orchestrator's journal here as JSON lines")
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
    handlers = {"simulate": simulate, "quote": quote, "regions": regions, "keygen": keygen,
                "local-deployment": local_deployment, "node": node, "orchestrate": orchestrate}
    if args.command in handlers:
        return handlers[args.command](args)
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
