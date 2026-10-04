"""Pure planning orchestration with an injected solver backend."""

from dataclasses import dataclass
from typing import Protocol

from bft_mas import __version__
from bft_mas.candidates import generate
from bft_mas.domain import GenerationResult, PlanningSnapshot, SolveResult, ValidationReport
from bft_mas.optimization.validator import validate_plan


class Solver(Protocol):
    def solve(self, snapshot: PlanningSnapshot, generation: GenerationResult,
              model_path: str | None = None) -> SolveResult: ...


@dataclass(frozen=True)
class PlanningResult:
    planning_status: str
    reason: str | None
    accepted: bool
    snapshot_id: str
    snapshot: PlanningSnapshot
    generation: GenerationResult
    solver: SolveResult | None = None
    validation: ValidationReport | None = None
    software_version: str = __version__


def plan(snapshot: PlanningSnapshot, solver: Solver, model_path: str | None = None) -> PlanningResult:
    generation = generate(snapshot)
    common = dict(snapshot_id=snapshot.snapshot_id, snapshot=snapshot, generation=generation)
    if not generation.candidate_search_complete:
        return PlanningResult("GENERATION_LIMIT", "enumeration limit exceeded before generation", False, **common)
    if any(not report.candidates for report in generation.reports):
        return PlanningResult("INFEASIBLE", "NO_FEASIBLE_CANDIDATE", False, **common)
    solved = solver.solve(snapshot, generation, model_path)
    validation = validate_plan(solved.plan, snapshot) if solved.plan is not None else None
    if validation is not None and not validation.valid:
        return PlanningResult("ERROR", "PLAN_VALIDATION_FAILED", False, **common, solver=solved, validation=validation)
    if solved.status in {"OPTIMAL", "FEASIBLE_LIMIT"} and solved.plan is None:
        return PlanningResult("ERROR", "SOLVER_RETURNED_NO_PLAN", False, **common, solver=solved)
    if solved.status == "OPTIMAL" or (solved.status == "FEASIBLE_LIMIT" and snapshot.config.accept_feasible):
        return PlanningResult("PLANNED", None, True, **common, solver=solved, validation=validation)
    statuses = {
        "FEASIBLE_LIMIT": ("UNRESOLVED", "FEASIBLE_INCUMBENT_NOT_ACCEPTED"),
        "NO_SOLUTION_LIMIT": ("UNRESOLVED", "SOLVER_LIMIT_WITHOUT_INCUMBENT"),
        "INFEASIBLE": ("INFEASIBLE", "BATCH_CAPACITY_INFEASIBLE"),
        "ERROR": ("ERROR", solved.error or "SOLVER_ERROR"),
    }
    status, reason = statuses.get(solved.status, ("ERROR", "UNKNOWN_SOLVER_STATUS"))
    return PlanningResult(status, reason, False, **common, solver=solved, validation=validation)
