"""Exercise stdout, file output, error handling, and executable entry point."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from lm_eval_adapter import load_json
from lm_eval_adapter.cli import main

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"


def args_for(results):
    """Build command arguments with the synthetic profile."""
    return ["--profile", str(FIXTURES / "profile.json"), "--results", str(results)]


def test_stdout_report(capsys):
    """Emit a complete JSON report without log noise on stdout."""
    assert main(args_for(FIXTURES / "results.json")) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["bundle"]["schema_version"] == "evaluation-gate/v1"
    assert report["decision"]["passed"]
    assert report["decision"]["findings"][0]["status"] == "pass"


@pytest.mark.parametrize("case,status", [("fail", "fail"), ("missing", "missing")])
def test_blocked_gate_writes_report(tmp_path, case, status):
    """A blocked decision remains inspectable despite its nonzero exit code."""
    results = load_json(FIXTURES / "results.json")
    if case == "missing":
        results["results"].clear()
    else:
        results["results"]["fixture_capability"]["acc,none"] = 0.1
    path = tmp_path / "results.json"
    path.write_text(json.dumps(results), encoding="utf-8")
    output = tmp_path / "report.json"
    assert main(args_for(path) + ["--output", str(output)]) == 1
    assert load_json(output)["decision"]["findings"][0]["status"] == status


def test_invalid_input_does_not_write_report(tmp_path, capsys):
    """Invalid input must not leave an apparently valid result artifact."""
    path = tmp_path / "invalid.json"
    path.write_text("not JSON", encoding="utf-8")
    output = tmp_path / "report.json"
    assert main(args_for(path) + ["--output", str(output)]) == 2
    assert not output.exists()
    assert "lm-eval-adapter:" in capsys.readouterr().err


def test_does_not_overwrite_existing_output(tmp_path):
    """Preserve existing files, including input files passed as output paths."""
    output = tmp_path / "report.json"
    output.write_text("keep me", encoding="utf-8")
    assert main(args_for(FIXTURES / "results.json") + ["--output", str(output)]) == 2
    assert output.read_text(encoding="utf-8") == "keep me"


def test_missing_file_is_actionable(tmp_path, capsys):
    """Report input paths on I/O errors without a traceback."""
    assert main(args_for(tmp_path / "absent.json")) == 2
    assert "absent.json" in capsys.readouterr().err


def test_entry_point_from_unrelated_working_directory(tmp_path):
    """Resolve contribution imports independently of the current directory."""
    result = subprocess.run(
        [sys.executable, str(ROOT / "run.py"), *args_for(FIXTURES / "results.json")],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["decision"]["passed"]
