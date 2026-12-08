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
    # Placeholders such as C:\Users\<you>\ are allowed; real user names are not.
    "windows user path": re.compile(r"[A-Za-z]:\\" + r"Users\\[^\\\s<]+", re.IGNORECASE),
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


@pytest.mark.parametrize(
    ("label", "sample"),
    [
        ("private key", "-----BEGIN " + "RSA PRIVATE KEY-----"),
        ("github token", "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"),
        ("openai-style key", "sk-" + "synthetic0000000000000000"),
        ("aws access key", "AKIA" + "SYNTHETIC0000000"),
        ("windows user path", "C:\\" + "Users\\alice\\project"),
        ("posix home path", "/home/" + "alice/project"),
    ],
)
def test_secret_patterns_detect_synthetic_samples(label: str, sample: str) -> None:
    """The scanner must actually catch what it claims to catch (no false sense of safety)."""
    assert SECRET_PATTERNS[label].search(sample)


def test_placeholder_paths_and_example_emails_allowed() -> None:
    assert not SECRET_PATTERNS["windows user path"].search("C:\\" + "Users\\<you>\\OpenSource")
    assert "dev@example.com".endswith(ALLOWED_EMAIL_DOMAINS)
    assert not ("someone" + "@" + "private-mail.test").endswith(ALLOWED_EMAIL_DOMAINS)


def test_roadmap_lists_all_milestones() -> None:
    roadmap = (REPO_ROOT / "ROADMAP.md").read_text(encoding="utf-8")
    for milestone in ["M0", "M1", "M2", "M3", "M4", "M5", "M6"]:
        assert re.search(rf"^## {milestone}\b", roadmap, re.MULTILINE), milestone


def test_no_database_files_tracked() -> None:
    suspicious = [
        f for f in tracked_files() if f.endswith((".db", ".sqlite", ".sqlite3", ".db-wal"))
    ]
    assert suspicious == []
