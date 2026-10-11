"""SCIP adapter; domain/application code does not import PySCIPOpt."""

from collections import defaultdict
from time import perf_counter

from bft_mas.domain import AssignmentPlan, GenerationResult, PlanningSnapshot, SolveResult, objective

MAX_OBJECTIVE = 10**12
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


TIE_BREAK_BLOCK = 10**6      # largest combined rank in one solve; small enough to be solved exactly


def _in_some_optimum(snapshot, generation, optimum):
    """Candidate IDs that the linear relaxation cannot rule out of every optimal plan, or None.

    For LP duals (mu per task, pi <= 0 per agent) every plan costs at least the LP value plus the
    reduced costs of its candidates. A candidate whose reduced cost exceeds optimum - LP value is
    therefore in no optimal plan. The duals are checked before they are trusted.
    """
    from pyscipopt import Model, SCIP_PARAMSETTING, quicksum

    lp = Model("relaxation")
    lp.hideOutput()
    lp.setPresolve(SCIP_PARAMSETTING.OFF)
    lp.setHeuristics(SCIP_PARAMSETTING.OFF)
    lp.disablePropagation()
    lp.setParam("parallel/maxnthreads", 1)
    task_rows, columns, by_agent = {}, {}, defaultdict(list)
    for report in generation.reports:
        for c in report.candidates:
            columns[c.candidate_id] = lp.addVar(vtype="C", lb=0.0, obj=c.total_cost)
            for member in c.members:
                by_agent[member].append(columns[c.candidate_id])
        task_rows[report.task_id] = lp.addCons(quicksum(columns[c.candidate_id] for c in report.candidates) == 1)
    slots = {a.agent_id: a.available_slots for a in snapshot.agents}
    agent_rows = {agent: lp.addCons(quicksum(used) <= slots[agent]) for agent, used in by_agent.items()
                  if len(used) > slots[agent]}
    lp.optimize()
    if str(lp.getStatus()) != "optimal":
        return None
    value = lp.getObjVal()
    mu = {task_id: lp.getDualsolLinear(row) for task_id, row in task_rows.items()}
    pi = {agent: lp.getDualsolLinear(row) for agent, row in agent_rows.items()}
    tolerance = 1e-6 * max(1.0, abs(optimum))
    reduced = {c.candidate_id: c.total_cost - mu[r.task_id] - sum(pi.get(m, 0.0) for m in c.members)
               for r in generation.reports for c in r.candidates}
    dual_value = sum(mu.values()) + sum(pi[agent] * slots[agent] for agent in pi)
    if (max(pi.values(), default=0.0) > tolerance or min(reduced.values()) < -tolerance
            or abs(dual_value - value) > tolerance or value > optimum + tolerance):
        return None                                   # not a trustworthy dual solution
    return {candidate_id for candidate_id, rc in reduced.items() if rc <= optimum - value + tolerance}


def _break_ties(snapshot, model, generation, variables, incumbent, deadline):
    """Among the optimal plans, the lexicographically first: task by task in ID order, the earliest
    candidate of its report that an optimal plan can still use. None if it cannot be completed."""
    from pyscipopt import SCIP_PARAMSETTING, quicksum

    optimum = sum(c.total_cost for c in incumbent)
    current = {c.task_id: c for c in incumbent}       # an optimal plan that respects every choice fixed so far
    # Most candidates are in no optimal plan. Rule those out first, so that few tasks need a re-solve.
    possible = _in_some_optimum(snapshot, generation, optimum)
    viable = {r.task_id: [c for c in r.candidates if possible is None or c.candidate_id in possible or c == current[r.task_id]]
              for r in generation.reports}
    model.freeTransform()
    model.setPresolve(SCIP_PARAMSETTING.OFF)          # these re-solves are small; presolving costs more than it saves
    for report in generation.reports:
        kept = {c.candidate_id for c in viable[report.task_id]}
        for candidate in report.candidates:
            if candidate.candidate_id not in kept:
                model.chgVarUb(variables[candidate.candidate_id], 0.0)
    model.addCons(quicksum(c.total_cost * variables[c.candidate_id]
                           for candidates in viable.values() for c in candidates) <= optimum)
    order = sorted(viable)
    while order:
        # Take as many tasks as fit one solve: their ranks combine into one number, earlier tasks most significant.
        block, combined = [order.pop(0)], 0
        combined = len(viable[block[0]])
        while order and combined * len(viable[order[0]]) <= TIE_BREAK_BLOCK:
            combined *= len(viable[order[0]])
            block.append(order.pop(0))
        if any(viable[task_id][0] != current[task_id] for task_id in block):     # an earlier candidate may be optimal
            remaining = deadline - perf_counter()
            if remaining <= 0:
                return None
            terms, weight = [], 1
            for task_id in reversed(block):
                terms += [weight * rank * variables[c.candidate_id] for rank, c in enumerate(viable[task_id])]
                weight *= len(viable[task_id])
            model.setParam("limits/time", remaining)
            model.setObjective(quicksum(terms), "minimize")
            model.optimize()
            if str(model.getStatus()) != "optimal":
                return None
            solution = model.getBestSol()
            current = {c.task_id: c for others in viable.values() for c in others
                       if model.getSolVal(solution, variables[c.candidate_id]) > 0.5}
            model.freeTransform()
        for task_id in block:
            model.chgVarLb(variables[current[task_id].candidate_id], 1.0)
    chosen = tuple(current[report.task_id] for report in generation.reports if report.task_id in current)
    # Guard against solver tolerances on the cost constraint: the result must cost exactly the optimum.
    if len(chosen) != len(generation.reports) or sum(c.total_cost for c in chosen) != optimum:
        return None
    return chosen


class ScipSolver:
    def solve(self, snapshot: PlanningSnapshot, generation: GenerationResult,
              model_path: str | None = None) -> SolveResult:
        start = perf_counter()
        if (generation.status, generation.candidate_search_complete) not in (("COMPLETE", True), ("BOUNDED", False)):
            return SolveResult("ERROR", error="refusing an incomplete candidate search")
        if ({r.task_id for r in generation.reports} != {t.task_id for t in snapshot.tasks}
                or len(generation.reports) != len(snapshot.tasks)):
            return SolveResult("ERROR", error="candidate reports do not cover the batch exactly once")
        if any(not r.candidates for r in generation.reports):
            return SolveResult("ERROR", error="empty candidate pool must be diagnosed before solving")
        upper = sum(max(c.total_cost for c in r.candidates) for r in generation.reports)
        if upper > MAX_OBJECTIVE:
            return SolveResult("ERROR", error=f"objective range exceeds {MAX_OBJECTIVE}; use coarser credit units or smaller prices")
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
                    var = model.addVar(name=f"x_{len(variables)}", vtype="B", obj=candidate.total_cost)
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
            bound = model.getDualbound()
            gap = model.getGap() if incumbent is not None else None
            bound = None if model.isInfinity(abs(bound)) else bound
            gap = None if gap is not None and model.isInfinity(abs(gap)) else gap
            plan = tie_break = None
            if incumbent is not None and status in {"OPTIMAL", "FEASIBLE_LIMIT"}:
                selected = tuple(c for report in generation.reports for c in report.candidates
                                 if model.getSolVal(incumbent, variables[c.candidate_id]) > 0.5)
                if status == "OPTIMAL":       # equal-cost optimal plans exist: return the one fixed by rule
                    canonical = _break_ties(snapshot, model, generation, variables, selected,
                                            start + snapshot.config.solver_time_limit_ms / 1000)
                    tie_break = "INCOMPLETE" if canonical is None else "LEXICOGRAPHIC"
                    selected = canonical or selected
                plan = AssignmentPlan(snapshot.snapshot_id, selected, objective(selected))
            return SolveResult(status, native, plan, bound, gap, (perf_counter() - start) * 1000, version,
                               f"unexpected solver status: {native}" if status == "ERROR" else None, tie_break)
        except Exception as exc:
            return SolveResult("ERROR", duration_ms=(perf_counter() - start) * 1000,
                               solver_version=version, error=f"{type(exc).__name__}: {exc}")
