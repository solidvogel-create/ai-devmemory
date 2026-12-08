"""Health check for a project database (ADR-0007: failures must be visible)."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from datetime import datetime

from ai_devmemory import repository
from ai_devmemory.errors import ValidationError
from ai_devmemory.models import Check
from ai_devmemory.schema import SCHEMA_VERSION
from ai_devmemory.validation import TIMESTAMP_FORMAT, utc_now

CLOCK_TOLERANCE_HOURS = 5 / 60


def _hours_between(earlier: str, later: str) -> float:
    delta = datetime.strptime(later, TIMESTAMP_FORMAT) - datetime.strptime(
        earlier, TIMESTAMP_FORMAT
    )
    return delta.total_seconds() / 3600


def run_checks(
    connection: sqlite3.Connection,
    *,
    clock: Callable[[], str] = utc_now,
    max_age_hours: float | None = None,
) -> list[Check]:
    """Inspect the database. A check with ``ok=False`` means the user must act.

    ``max_age_hours`` turns "no write for longer than this" into a failure, so a
    memory that silently stopped being written is noticed.
    """
    if max_age_hours is not None and max_age_hours <= 0:
        raise ValidationError("--max-age-hours must be greater than 0")
    checks: list[Check] = []

    version = repository.schema_version(connection)
    checks.append(
        Check("schema", version == SCHEMA_VERSION, f"version {version} (tool: {SCHEMA_VERSION})")
    )

    integrity = [str(row[0]) for row in connection.execute("PRAGMA integrity_check")]
    checks.append(Check("integrity", integrity == ["ok"], "; ".join(integrity[:5])))

    broken = connection.execute("PRAGMA foreign_key_check").fetchall()
    checks.append(
        Check(
            "foreign_keys", not broken, "ok" if not broken else f"{len(broken)} broken references"
        )
    )

    if repository.has_fts(connection):
        try:
            # rank = 1 makes FTS5 compare the index with the entry table as well; the
            # plain form only checks the index against itself (external-content table).
            connection.execute(
                "INSERT INTO entry_fts(entry_fts, rank) VALUES ('integrity-check', 1)"
            )
            checks.append(Check("search_index", True, "FTS5 index consistent"))
        except sqlite3.DatabaseError as error:
            checks.append(Check("search_index", False, f"FTS5 index is inconsistent: {error}"))
    else:
        checks.append(Check("search_index", True, "no FTS5 index; search uses the LIKE fallback"))

    live, deleted = connection.execute(
        "SELECT coalesce(sum(deleted_at IS NULL), 0), coalesce(sum(deleted_at IS NOT NULL), 0)"
        " FROM entry"
    ).fetchone()
    checks.append(Check("entries", True, f"{live} active, {deleted} deleted"))

    last = repository.last_event_time(connection)
    if last is None:
        checks.append(Check("last_write", max_age_hours is None, "no write recorded"))
    else:
        age = _hours_between(last, clock())
        if age < -CLOCK_TOLERANCE_HOURS:
            # A write "from the future" would make every age check pass: report it.
            detail = f"{last} is in the future; check the system clock"
            checks.append(Check("last_write", False, detail))
        else:
            age = max(0.0, age)
            too_old = max_age_hours is not None and age > max_age_hours
            detail = f"{last} ({age:.1f} h ago)"
            if too_old:
                detail += f"; older than the allowed {max_age_hours:g} h"
            checks.append(Check("last_write", not too_old, detail))
    return checks
