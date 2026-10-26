import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from bft_mas.interfaces.cli import main

ROOT = Path(__file__).resolve().parents[1]
SOURCE = {**os.environ, "PYTHONPATH": str(ROOT / "src")}     # the command runs this tree's package, not another install


@pytest.mark.parametrize("name,code,status", [("direct", 0, "PLANNED"), ("cft_f1", 0, "PLANNED"),
                                             ("bft_f1", 0, "PLANNED"), ("infeasible_capacity", 3, "INFEASIBLE")])
def test_cli_json(name, code, status):
    result = subprocess.run([sys.executable, "-m", "bft_mas", "plan", str(ROOT / "examples" / f"{name}.json")],
                            capture_output=True, text=True, env=SOURCE)
    assert result.returncode == code, result.stderr
    artifact = json.loads(result.stdout)
    assert artifact["planning_status"] == status
    assert artifact["snapshot_id"]


def test_validate_and_export(tmp_path, capsys):
    source = ROOT / "examples" / "bft_f1.json"
    assert main(["validate", str(source)]) == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["planning_status"] == "VALID"
    assert (summary["tasks"], summary["agents"], summary["regions"]) == (1, 4, 2)
    output, model = tmp_path / "plan.json", tmp_path / "plan.lp"
    assert main(["plan", str(source), "--output", str(output), "--export-model", str(model)]) == 0
    assert json.loads(output.read_text()) == json.loads(capsys.readouterr().out)
    assert model.is_file()
    assert "Binary" in model.read_text() or "Binaries" in model.read_text()


def test_invalid_input_and_missing_file(tmp_path, capsys):
    source = tmp_path / "bad.json"
    for version in (1, 2, 3):                   # earlier schema versions are rejected, not migrated
        source.write_text(json.dumps({"schema_version": version}))
        assert main(["validate", str(source)]) == 2
        assert json.loads(capsys.readouterr().out)["planning_status"] == "INVALID_INPUT"
    assert main(["validate", str(tmp_path / "absent.json")]) == 5
    assert json.loads(capsys.readouterr().out)["planning_status"] == "ERROR"


def test_generation_override(capsys):
    source = ROOT / "examples" / "feasible_capacity.json"
    assert main(["plan", str(source), "--generation-limit", "9", "--search", "exact"]) == 4
    artifact = json.loads(capsys.readouterr().out)
    assert artifact["planning_status"] == "GENERATION_LIMIT"
    assert artifact["solver"] is None
    assert main(["plan", str(source), "--generation-limit", "10", "--search", "exact"]) == 0
    assert json.loads(capsys.readouterr().out)["accepted"]


def test_search_override(capsys):
    source = ROOT / "examples" / "feasible_capacity.json"
    assert main(["plan", str(source), "--generation-limit", "9"]) == 0          # auto: bounded above the limit
    artifact = json.loads(capsys.readouterr().out)
    assert (artifact["planning_status"], artifact["reason"]) == ("PLANNED", "BOUNDED_SEARCH")
    assert artifact["generation"]["status"] == "BOUNDED"
    assert not artifact["generation"]["candidate_search_complete"]
    assert artifact["solver"]["plan"]["objective"]["planned_cost"] == 151
    assert main(["plan", str(source), "--search", "bounded"]) == 0
    assert json.loads(capsys.readouterr().out)["snapshot"]["config"]["search"] == "bounded"
    source = ROOT / "examples" / "infeasible_capacity.json"
    assert main(["plan", str(source), "--search", "bounded"]) == 4             # a pool cannot prove infeasibility
    artifact = json.loads(capsys.readouterr().out)
    assert (artifact["planning_status"], artifact["reason"]) == ("UNRESOLVED", "BOUNDED_SEARCH_NO_PLAN")


def test_cannot_overwrite_scenario(tmp_path, capsys):
    source = tmp_path / "input.json"
    source.write_text((ROOT / "examples" / "direct.json").read_text())
    original = source.read_bytes()
    assert main(["plan", str(source), "--output", str(source)]) == 2
    assert source.read_bytes() == original
    assert json.loads(capsys.readouterr().out)["error"]["path"] == "paths"


SIMULATIONS = ROOT / "examples" / "simulation"


# Committee tasks whose members write the same result differently cannot agree (DEC-60).
FAILING = {"math_bft": {"task-1"}, "priced_batch": {"c1", "m2"}}


RANK = {"bft_rank_f1", "math_bft_rank"}          # rank-pbft-sim-v1 (DEC-69)


@pytest.mark.parametrize("name", ["direct", "cft_f1", "bft_f1", "math_bft", "code_cft", "priced_batch",
                                  "bft_rank_f1", "math_bft_rank"])
def test_simulate_examples(name, tmp_path, capsys):
    output, failing = tmp_path / "run.json", FAILING.get(name, set())
    assert main(["simulate", str(SIMULATIONS / f"{name}.json"), "--output", str(output)]) == (7 if failing else 0)
    printed = json.loads(capsys.readouterr().out)
    assert printed == json.loads(output.read_text())
    assert printed["run_status"] == ("COMPLETED_WITH_FAILURES" if failing else "COMPLETED")
    assert printed["planning"]["planning_status"] == "PLANNED"
    for t in printed["tasks"]:
        assert t["agreement_backend"] == ("rank-pbft-sim-v1" if name in RANK else "central-sim-v1")
        if t["task_id"] in failing:
            assert (t["state"], t["reason"], t["harness"]["correct"]) == ("FAILED", "NO_MATCHING_QUORUM", None)
        else:
            assert t["state"] == "SUCCEEDED" and t["harness"]["correct"]
    assert (printed["replications"] is None) == (name not in ("math_bft", "priced_batch", "math_bft_rank"))
    if name == "math_bft":                                   # 500 seeded replications of a heterogeneous committee
        summary = printed["replications"]["tasks"][0]
        assert printed["replications"]["count"] == 500 and summary["success_rate"] == 0.0
    if name == "math_bft_rank":                              # the same committee and draws, ranking instead of matching
        summary = printed["replications"]["tasks"][0]
        assert (summary["success_rate"], summary["deadline_miss_rate"], summary["correct_rate"]) == (0.988, 0.012, 1.0)


@pytest.mark.parametrize("change,code,status", [
    (lambda d: d["simulation"].update(planning_delay_ms=500), 6, "DISPATCH_REJECTED"),
    (lambda d: d["simulation"].update(faults=[{"id": "c", "kind": "cancel", "task_id": "task-1", "at_ms": 1}]),
     7, "COMPLETED_WITH_FAILURES"),
    (lambda d: d["planning"]["tasks"][0].update(budget=1), 3, "NOT_DISPATCHED"),
    (lambda d: d["planning"]["config"].update(solver_time_limit_ms=0), 4, "NOT_DISPATCHED"),
    (lambda d: d["simulation"].update(seed=1), 2, "INVALID_INPUT"),
])
def test_simulate_exit_codes(tmp_path, capsys, change, code, status):
    data = json.loads((SIMULATIONS / "bft_f1.json").read_text())
    change(data)
    source, output = tmp_path / "sim.json", tmp_path / "run.json"
    source.write_text(json.dumps(data))
    assert main(["simulate", str(source), "--output", str(output)]) == code
    assert json.loads(capsys.readouterr().out)["run_status"] == status
    assert output.exists() == (status != "INVALID_INPUT")        # input errors are printed, not saved


def test_simulate_and_plan_inputs_are_not_interchangeable(tmp_path, capsys):
    assert main(["simulate", str(ROOT / "examples" / "bft_f1.json")]) == 2
    assert json.loads(capsys.readouterr().out)["run_status"] == "INVALID_INPUT"
    assert main(["plan", str(SIMULATIONS / "bft_f1.json")]) == 2
    assert json.loads(capsys.readouterr().out)["planning_status"] == "INVALID_INPUT"
    source = SIMULATIONS / "bft_f1.json"
    assert main(["simulate", str(source), "--output", str(source)]) == 2
    assert main(["simulate", str(tmp_path / "absent.json")]) == 5
    assert json.loads(capsys.readouterr().out.splitlines()[-1])["run_status"] == "ERROR"
