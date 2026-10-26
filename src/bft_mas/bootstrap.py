"""Wire the initial application to the SCIP backend."""

from bft_mas.application import plan
from bft_mas.optimization.scip import ScipSolver


def plan_snapshot(snapshot, model_path=None):
    return plan(snapshot, ScipSolver(), model_path)


def simulate_input(sim):
    from bft_mas.simulation import simulate

    return simulate(sim, ScipSolver())


def orchestrate_batch(batch, deployment, key, host=None, port=None, sink=None):
    """Run a batch over the network with the SCIP backend (blocks until the run closes). The solver
    library is loaded first, so that loading it is not counted against the batch's deadlines."""
    import asyncio

    import pyscipopt  # noqa: F401

    from bft_mas.network.orchestrator import orchestrate

    return asyncio.run(orchestrate(batch, deployment, key, ScipSolver(), host, port, sink))
