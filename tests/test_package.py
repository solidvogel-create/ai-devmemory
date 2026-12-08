"""Package metadata, CLI and environment check (M0 acceptance criteria AC-M0-05/06)."""

from __future__ import annotations

import subprocess
import sys
import tomllib

import pytest

import ai_devmemory
from ai_devmemory.cli import main
from ai_devmemory.environment import check_environment
from tests.conftest import REPO_ROOT


def test_version_matches_pyproject() -> None:
    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["project"]["version"] == ai_devmemory.__version__


def test_core_has_no_runtime_dependencies() -> None:
    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["project"]["dependencies"] == []


def test_cli_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["--version"])
    assert exit_info.value.code == 0
    assert capsys.readouterr().out.strip() == f"ai-devmemory {ai_devmemory.__version__}"


def test_cli_env_reports_ok(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["env"]) == 0
    out = capsys.readouterr().out
    assert "status        OK" in out
    assert "sqlite" in out


def test_cli_without_command_prints_help(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 0
    assert "usage: ai-devmemory" in capsys.readouterr().out


def test_cli_rejects_unknown_command() -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["does-not-exist"])
    assert exit_info.value.code == 2


def test_module_entry_point() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "ai_devmemory", "--version"],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert result.returncode == 0
    assert ai_devmemory.__version__ in result.stdout


def test_environment_report_is_plain_data() -> None:
    report = check_environment()
    assert report.python_ok
    assert report.json_available
    assert report.ok
    assert len(report.as_lines()) == 7
