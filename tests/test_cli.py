import json
from pathlib import Path
import subprocess
import sys

import pytest

from bft_mas.interfaces.cli import main

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("name,code,status", [("direct", 0, "PLANNED"), ("cft_f1", 0, "PLANNED"),
                                             ("bft_f1", 0, "PLANNED"), ("infeasible_capacity", 3, "INFEASIBLE")])
def test_cli_json(name, code, status):
    result = subprocess.run([sys.executable, "-m", "bft_mas", "plan", str(ROOT / "examples" / f"{name}.json")],
                            capture_output=True, text=True)
    assert result.returncode == code, result.stderr
    artifact = json.loads(result.stdout)
    assert artifact["planning_status"] == status
    assert artifact["snapshot_id"]


def test_validate_and_export(tmp_path, capsys):
    source = ROOT / "examples" / "bft_f1.json"
    assert main(["validate", str(source)]) == 0
    assert json.loads(capsys.readouterr().out)["planning_status"] == "VALID"
    output, model = tmp_path / "plan.json", tmp_path / "plan.lp"
    assert main(["plan", str(source), "--output", str(output), "--export-model", str(model)]) == 0
    assert json.loads(output.read_text()) == json.loads(capsys.readouterr().out)
    assert model.is_file()
    assert "Binary" in model.read_text() or "Binaries" in model.read_text()


def test_invalid_input_and_missing_file(tmp_path, capsys):
    source = tmp_path / "bad.json"
    source.write_text('{"schema_version": 1}')
    assert main(["validate", str(source)]) == 2
    assert json.loads(capsys.readouterr().out)["planning_status"] == "INVALID_INPUT"
    assert main(["validate", str(tmp_path / "absent.json")]) == 5
    assert json.loads(capsys.readouterr().out)["planning_status"] == "ERROR"


def test_generation_override(capsys):
    source = ROOT / "examples" / "feasible_capacity.json"
    assert main(["plan", str(source), "--generation-limit", "9"]) == 4
    artifact = json.loads(capsys.readouterr().out)
    assert artifact["planning_status"] == "GENERATION_LIMIT"
    assert artifact["solver"] is None
    assert main(["plan", str(source), "--generation-limit", "10"]) == 0
    assert json.loads(capsys.readouterr().out)["accepted"]


def test_cannot_overwrite_scenario(tmp_path, capsys):
    source = tmp_path / "input.json"
    source.write_text((ROOT / "examples" / "direct.json").read_text())
    original = source.read_bytes()
    assert main(["plan", str(source), "--output", str(source)]) == 2
    assert source.read_bytes() == original
    assert json.loads(capsys.readouterr().out)["error"]["path"] == "paths"
