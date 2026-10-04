"""SCIP adapter; domain/application code does not import PySCIPOpt."""

from collections import defaultdict
from time import perf_counter

from bft_mas.domain import AssignmentPlan, GenerationResult, PlanningSnapshot, SolveResult, objective

MAX_SCALED_OBJECTIVE = 10**12
LIMIT_STATUSES = frozenset({
    "timelimit", "nodelimit", "totalnodelimit", "stallnodelimit", "memlimit", "gaplimit",
    "sollimit", "bestsollimit", "restartlimit", "userinterrupt", "primal_limit", "dual_limit",
})


def map_status(native_status: str, has_incumbent: bool) -> str:
    if native_status == "optimal":
        return "OPTIMAL" if has_incumbent else "ERROR"
    if native_status == "infeasible":
        return "INFEASIBLE" if not has_incumbent else "ERROR"
    if native_status in LIMIT_STATUSES:
        return "FEASIBLE_LIMIT" if has_incumbent else "NO_SOLUTION_LIMIT"
    return "ERROR"


class ScipSolver:
    def solve(self, snapshot: PlanningSnapshot, generation: GenerationResult,
              model_path: str | None = None) -> SolveResult:
        start = perf_counter()
        if not generation.candidate_search_complete or generation.status != "COMPLETE":
            return SolveResult("ERROR", error="refusing an incomplete candidate search")
        if ({r.task_id for r in generation.reports} != {t.task_id for t in snapshot.tasks}
                or len(generation.reports) != len(snapshot.tasks)):
            return SolveResult("ERROR", error="candidate reports do not cover the batch exactly once")
        if any(not r.candidates for r in generation.reports):
            return SolveResult("ERROR", error="empty candidate pool must be diagnosed before solving")
        upper = sum(max(c.scaled_objective for c in r.candidates) for r in generation.reports)
        if upper > MAX_SCALED_OBJECTIVE:
            return SolveResult("ERROR", error=f"scaled objective range exceeds {MAX_SCALED_OBJECTIVE}; use coarser units or smaller prices/weights")
        version = None
        try:
            import pyscipopt
            from pyscipopt import Model, quicksum

            model = Model("strict_batch_assignment")
            model.hideOutput()
            version = f"PySCIPOpt {pyscipopt.__version__}; SCIP {model.getMajorVersion()}.{model.getMinorVersion()}.{model.getTechVersion()}"
            model.setParam("limits/time", snapshot.config.solver_time_limit_ms / 1000)
            model.setParam("randomization/randomseedshift", snapshot.config.seed)
            model.setParam("parallel/maxnthreads", 1)
            # The objective is integral; no configured relative-gap early stop.
            model.setParam("limits/gap", 0.0)
            model.setParam("limits/absgap", 0.0)
            variables, by_agent = {}, defaultdict(list)
            for report in generation.reports:
                task_variables = []
                for candidate in report.candidates:
                    var = model.addVar(name=f"x_{len(variables)}", vtype="B", obj=candidate.scaled_objective)
                    variables[candidate.candidate_id] = var
                    task_variables.append(var)
                    for member in candidate.members:
                        by_agent[member].append(var)
                model.addCons(quicksum(task_variables) == 1, name=f"task_{len(model.getConss())}")
            for i, agent in enumerate(snapshot.agents):
                if by_agent[agent.agent_id]:
                    model.addCons(quicksum(by_agent[agent.agent_id]) <= agent.available_slots, name=f"capacity_{i}")
            if model_path:
                model.writeProblem(model_path, verbose=False)
            model.optimize()
            native = str(model.getStatus())
            incumbent = model.getBestSol()
            status = map_status(native, incumbent is not None)
            plan = None
            if incumbent is not None and status in {"OPTIMAL", "FEASIBLE_LIMIT"}:
                selected = tuple(c for report in generation.reports for c in report.candidates
                                 if model.getSolVal(incumbent, variables[c.candidate_id]) > 0.5)
                plan = AssignmentPlan(snapshot.snapshot_id, selected, objective(selected, snapshot.config))
            bound = model.getDualbound()
            gap = model.getGap() if incumbent is not None else None
            bound = None if model.isInfinity(abs(bound)) else bound
            gap = None if gap is not None and model.isInfinity(abs(gap)) else gap
            return SolveResult(status, native, plan, bound, gap, (perf_counter() - start) * 1000,
                               version, f"unexpected solver status: {native}" if status == "ERROR" else None)
        except Exception as exc:
            return SolveResult("ERROR", duration_ms=(perf_counter() - start) * 1000,
                               solver_version=version, error=f"{type(exc).__name__}: {exc}")
