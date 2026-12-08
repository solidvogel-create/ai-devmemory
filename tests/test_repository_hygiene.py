"""Repository hygiene checks (AC-M0-01, AC-M0-08, AC-M0-09).

* every required project document exists and is not empty,
* no tracked file contains obvious credentials, private e-mail addresses or
  absolute paths of a developer machine,
* the roadmap lists all milestones M0-M6.
"""

from __future__ import annotations

import re
import subprocess

import pytest

from tests.conftest import REPO_ROOT

REQUIRED_DOCS = [
    "README.md",
    "ROADMAP.md",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "LICENSE",
    "CLAUDE.md",
    "AGENTS.md",
    "docs/ARCHITECTURE.md",
    "docs/COMPETITIVE_ANALYSIS.md",
    "docs/THREAT_MODEL.md",
    "docs/DECISIONS.md",
    "docs/PROJECT_STATUS.md",
    "docs/TEST_REPORT.md",
    "docs/OPEN_ISSUES.md",
    "docs/TEST_STRATEGY.md",
    "docs/ACCEPTANCE_CRITERIA.md",
]

# Patterns are assembled from parts so that this file does not match itself.
SECRET_PATTERNS = {
    "private key": re.compile("-----BEGIN " + r"[A-Z ]*PRIVATE KEY-----"),
    "github token": re.compile(r"\bgh[pousr]_" + r"[A-Za-z0-9]{36,}\b"),
    "openai-style key": re.compile(r"\bsk-" + r"[A-Za-z0-9_-]{20,}\b"),
    "aws access key": re.compile(r"\bAKIA" + r"[0-9A-Z]{16}\b"),
    "windows user path": re.compile(r"[A-Za-z]:\\" + r"Users\\[^\\\s]+", re.IGNORECASE),
    "posix home path": re.compile(r"/(?:home|Users)/" + r"[a-z][a-z0-9_-]+/", re.IGNORECASE),
}
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
ALLOWED_EMAIL_DOMAINS = ("example.com", "example.org", "anthropic.com", "users.noreply.github.com")


def tracked_files() -> list[str]:
    result = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    return [line for line in result.stdout.splitlines() if line]


@pytest.mark.parametrize("relative", REQUIRED_DOCS)
def test_required_document_present(relative: str) -> None:
    path = REPO_ROOT / relative
    assert path.is_file(), f"missing {relative}"
    assert path.read_text(encoding="utf-8").strip(), f"{relative} is empty"


def test_no_secrets_private_emails_or_machine_paths() -> None:
    findings: list[str] = []
    for relative in tracked_files():
        path = REPO_ROOT / relative
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for label, pattern in SECRET_PATTERNS.items():
            if pattern.search(text):
                findings.append(f"{relative}: {label}")
        for match in EMAIL.findall(text):
            if not match.lower().endswith(ALLOWED_EMAIL_DOMAINS):
                findings.append(f"{relative}: e-mail address")
    assert findings == []


def test_roadmap_lists_all_milestones() -> None:
    roadmap = (REPO_ROOT / "ROADMAP.md").read_text(encoding="utf-8")
    for milestone in ["M0", "M1", "M2", "M3", "M4", "M5", "M6"]:
        assert re.search(rf"^## {milestone}\b", roadmap, re.MULTILINE), milestone


def test_no_database_files_tracked() -> None:
    suspicious = [
        f for f in tracked_files() if f.endswith((".db", ".sqlite", ".sqlite3", ".db-wal"))
    ]
    assert suspicious == []
