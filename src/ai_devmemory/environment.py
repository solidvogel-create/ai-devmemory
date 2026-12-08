"""Environment checks for the runtime AI DevMemory depends on.

M0 scope: report whether the interpreter and its bundled SQLite provide what the
planned core needs (Python >= 3.11, SQLite FTS5, JSON functions). No network access,
no file writes.
"""

from __future__ import annotations

import platform
import sqlite3
import sys
from dataclasses import dataclass

from ai_devmemory import __version__

MIN_PYTHON = (3, 11)


@dataclass(frozen=True)
class EnvironmentReport:
    """Facts about the current runtime. All fields are plain data."""

    package_version: str
    python_version: str
    python_ok: bool
    platform: str
    sqlite_version: str
    fts5_available: bool
    json_available: bool

    @property
    def ok(self) -> bool:
        """True when every hard requirement is met. FTS5 is soft (LIKE fallback planned)."""
        return self.python_ok and self.json_available

    def as_lines(self) -> list[str]:
        """Human-readable report, one fact per line."""
        return [
            f"ai-devmemory {self.package_version}",
            f"python        {self.python_version} ({'ok' if self.python_ok else 'too old'})",
            f"platform      {self.platform}",
            f"sqlite        {self.sqlite_version}",
            f"fts5          {'available' if self.fts5_available else 'missing (fallback search)'}",
            f"json1         {'available' if self.json_available else 'missing'}",
            f"status        {'OK' if self.ok else 'NOT SUPPORTED'}",
        ]


def _sqlite_supports(statement: str) -> bool:
    """Run a probe statement on a private in-memory database."""
    connection = sqlite3.connect(":memory:")
    try:
        connection.execute(statement)
    except sqlite3.Error:
        return False
    else:
        return True
    finally:
        connection.close()


def check_environment() -> EnvironmentReport:
    """Collect the environment report. Side-effect free."""
    return EnvironmentReport(
        package_version=__version__,
        python_version=platform.python_version(),
        python_ok=sys.version_info[:2] >= MIN_PYTHON,
        platform=f"{platform.system()} {platform.release()}",
        sqlite_version=sqlite3.sqlite_version,
        fts5_available=_sqlite_supports("CREATE VIRTUAL TABLE probe USING fts5(body)"),
        json_available=_sqlite_supports("SELECT json('{\"a\": 1}')"),
    )
