"""Wire the initial application to the SCIP backend."""

from bft_mas.application import plan
from bft_mas.optimization.scip import ScipSolver


def plan_snapshot(snapshot, model_path=None):
    return plan(snapshot, ScipSolver(), model_path)
