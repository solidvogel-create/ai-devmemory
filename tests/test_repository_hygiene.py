"""Repository hygiene checks (AC-M0-01, AC-M0-08, AC-M0-09).

* every required project document exists and is not empty,
* no tracked file contains obvious credentials, private e-mail addresses or
  absolute paths of a developer machine,
* the roadmap lists all milestones M0-M6.
"""

from __future__ import annotations

import os
import re
import subprocess
from collections.abc import Mapping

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
    "github fine-grained token": re.compile(r"\bgithub" + r"_pat_[A-Za-z0-9_]{22,}\b"),
    "slack token": re.compile(r"\bxox" + r"[abeprs]-[A-Za-z0-9-]{10,}"),
    "google api key": re.compile(r"\bAIza" + r"[0-9A-Za-z_-]{35}\b"),
    "stripe live key": re.compile(r"\b[sr]k_" + r"live_[A-Za-z0-9]{16,}\b"),
    "json web token": re.compile(
        r"\beyJ" + r"[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"
    ),
    "password in url": re.compile(r"\b[a-z][a-z0-9+.-]*:" + r"//[^/\s:@]+:[^/\s:@]{3,}@"),
    "hard-coded credential": re.compile(
        r"(?i)\b(?:password|passwd|secret|api[_-]?key|access[_-]?token)\b"
        + r"""\s*[:=]\s*["'][^"'\s]{12,}["']"""
    ),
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
        ("github fine-grained token", "github" + "_pat_" + "0" * 30),
        ("slack token", "xo" + "xb-" + "1234567890-synthetic"),
        ("google api key", "AI" + "za" + "0" * 35),
        ("stripe live key", "sk" + "_live_" + "0" * 24),
        ("json web token", ".".join(["ey" + "J" + "0" * 12, "ey" + "J" + "1" * 12, "2" * 12])),
        ("password in url", "postgres://app:" + "synthetic" + "@db.invalid/x"),
        ("hard-coded credential", "pass" + 'word = "' + "synthetic-value-1" + '"'),
        ("windows user path", "C:\\" + "Users\\alice\\project"),
        ("posix home path", "/home/" + "alice/project"),
    ],
)
def test_secret_patterns_detect_synthetic_samples(label: str, sample: str) -> None:
    """The scanner must actually catch what it claims to catch (no false sense of safety)."""
    assert SECRET_PATTERNS[label].search(sample)


def _scan(text: str) -> list[str]:
    labels = [label for label, pattern in SECRET_PATTERNS.items() if pattern.search(text)]
    if any(not m.lower().endswith(ALLOWED_EMAIL_DOMAINS) for m in EMAIL.findall(text)):
        labels.append("e-mail address")
    return labels


def test_git_history_contains_no_secrets() -> None:
    """Everything ever committed is scanned, not only the current files: a secret that
    was committed and later removed is still public. Needs the full history (the CI
    checkout uses fetch-depth 0)."""
    result = subprocess.run(
        ["git", "log", "--all", "-p", "--no-color", "--format=commit %h"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
        timeout=120,
    )
    findings: set[str] = set()
    commit = "?"
    commits = 0
    for line in result.stdout.splitlines():
        if line.startswith("commit "):
            commit = line[7:]
            commits += 1
        elif line.startswith("+") and not line.startswith("+++"):
            findings.update(f"{commit}: {label}" for label in _scan(line[1:]))
    assert commits >= 1
    assert sorted(findings) == []


# Commits made before the project switched to the GitHub noreply address (OI-10).
# They cannot be changed without rewriting published history; the list must not grow.
COMMITS_WITH_PERSONAL_ADDRESS = frozenset(
    {"a91d5bf", "b2e3fc0", "a3d5fb7", "befa256", "fa7ea0b", "84ff497", "c13c0d1"}
)


def _trial_merge_commit(environ: Mapping[str, str]) -> str | None:
    """The throwaway merge commit of a pull-request CI run, if this is one.

    GitHub builds it only for the run (``refs/pull/<n>/merge``) and writes the account's
    primary address into it. It is on no branch, so it is not part of the history.
    """
    if re.fullmatch(r"refs/pull/\d+/merge", environ.get("GITHUB_REF", "")):
        return environ.get("GITHUB_SHA") or None
    return None


def test_trial_merge_commit_is_recognised_only_on_pull_request_refs() -> None:
    sha = "0123456789abcdef0123456789abcdef01234567"
    assert _trial_merge_commit({"GITHUB_REF": "refs/pull/7/merge", "GITHUB_SHA": sha}) == sha
    assert _trial_merge_commit({"GITHUB_REF": "refs/heads/main", "GITHUB_SHA": sha}) is None
    assert _trial_merge_commit({"GITHUB_REF": "refs/pull/7/head", "GITHUB_SHA": sha}) is None
    assert _trial_merge_commit({"GITHUB_REF": "refs/pull/7/merge"}) is None
    assert _trial_merge_commit({}) is None


def test_no_new_commit_exposes_a_personal_address() -> None:
    result = subprocess.run(
        ["git", "log", "--all", "--format=%H %ae %ce"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    allowed = (*ALLOWED_EMAIL_DOMAINS, "noreply" + "@" + "github.com")
    trial_merge = _trial_merge_commit(os.environ)
    exposed = set()
    for line in result.stdout.splitlines():
        commit, *addresses = line.split()
        if commit == trial_merge:
            continue
        if any(not address.lower().endswith(allowed) for address in addresses):
            exposed.add(commit[:7])
    assert exposed <= COMMITS_WITH_PERSONAL_ADDRESS, "a new commit carries a personal address"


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
