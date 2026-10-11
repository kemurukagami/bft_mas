"""Wire the initial application to the SCIP backend."""

from bft_mas.application import plan
from bft_mas.optimization.scip import ScipSolver


def plan_snapshot(snapshot, model_path=None):
    return plan(snapshot, ScipSolver(), model_path)


def simulate_input(sim):
    from bft_mas.simulation import simulate

    return simulate(sim, ScipSolver())
