"""Health check: failures must be visible (ADR-0007, AC-M1-07)."""

from __future__ import annotations

import pytest

from ai_devmemory import projects
from ai_devmemory.doctor import run_checks
from ai_devmemory.errors import ValidationError
from ai_devmemory.models import Check
from ai_devmemory.service import MemoryService
from tests.conftest import ServiceFactory, connection_of


def by_name(checks: list[Check]) -> dict[str, Check]:
    return {check.name: check for check in checks}


def test_healthy_project(service: MemoryService) -> None:
    entry = service.add_entry("note", "One")
    service.add_entry("note", "Two")
    service.delete_entry(entry.id)
    checks = run_checks(connection_of(service), clock=lambda: "2026-01-31T13:00:04Z")
    assert [check.name for check in checks] == [
        "schema",
        "integrity",
        "foreign_keys",
        "search_index",
        "entries",
        "last_write",
    ]
    assert all(check.ok for check in checks)
    report = by_name(checks)
    assert report["schema"].detail == "version 1 (tool: 1)"
    assert report["integrity"].detail == "ok"
    assert report["entries"].detail == "1 active, 1 deleted"
    assert report["last_write"].detail == "2026-01-31T12:00:04Z (1.0 h ago)"


def test_project_without_index_is_healthy(make_service: ServiceFactory) -> None:
    report = by_name(run_checks(connection_of(make_service(fts=False))))
    assert report["search_index"].ok
    assert "LIKE fallback" in report["search_index"].detail


def test_stale_memory_is_a_failure_when_a_limit_is_given(service: MemoryService) -> None:
    db = connection_of(service)

    def clock() -> str:
        return "2026-02-02T12:00:01Z"  # two days after the init event

    assert by_name(run_checks(db, clock=clock))["last_write"].ok
    assert by_name(run_checks(db, clock=clock, max_age_hours=72))["last_write"].ok
    stale = by_name(run_checks(db, clock=clock, max_age_hours=24))["last_write"]
    assert not stale.ok
    assert "older than the allowed 24 h" in stale.detail


def test_small_clock_skew_is_tolerated(service: MemoryService) -> None:
    # The init event is at 12:00:01; a reader whose clock is two minutes behind is fine.
    report = by_name(run_checks(connection_of(service), clock=lambda: "2026-01-31T11:58:00Z"))
    assert report["last_write"].ok
    assert report["last_write"].detail.endswith("(0.0 h ago)")


def test_write_from_the_future_is_a_failure(service: MemoryService) -> None:
    """Otherwise a wrong timestamp would make every staleness check pass forever."""
    checks = run_checks(
        connection_of(service), clock=lambda: "2020-01-01T00:00:00Z", max_age_hours=1
    )
    report = by_name(checks)
    assert not report["last_write"].ok
    assert "in the future" in report["last_write"].detail


@pytest.mark.parametrize("hours", [0, -1, -0.5])
def test_invalid_age_limit_rejected(service: MemoryService, hours: float) -> None:
    with pytest.raises(ValidationError):
        run_checks(connection_of(service), max_age_hours=hours)


def test_schema_mismatch_is_reported(service: MemoryService) -> None:
    db = connection_of(service)
    db.execute("UPDATE meta SET value = '0' WHERE key = 'schema_version'")
    report = by_name(run_checks(db))
    assert not report["schema"].ok
    assert report["schema"].detail == "version 0 (tool: 1)"


def test_broken_reference_is_reported(service: MemoryService) -> None:
    db = connection_of(service)
    db.execute("PRAGMA foreign_keys = OFF")
    db.execute("INSERT INTO entry_tag (entry_id, tag) VALUES ('missing-entry', 'orphan')")
    report = by_name(run_checks(db))
    assert not report["foreign_keys"].ok
    assert report["foreign_keys"].detail == "1 broken references"


def test_inconsistent_search_index_is_reported(service: MemoryService) -> None:
    if not projects.fts_wanted():
        pytest.skip("SQLite build without FTS5")
    entry = service.add_entry("note", "Indexed", "zebra")
    db = connection_of(service)
    db.execute("DROP TRIGGER entry_fts_au")
    db.execute("UPDATE entry SET body = 'giraffe' WHERE id = ?", (entry.id,))
    report = by_name(run_checks(db))
    assert not report["search_index"].ok
    assert "inconsistent" in report["search_index"].detail


def test_empty_event_log(service: MemoryService) -> None:
    db = connection_of(service)
    db.execute("DROP TRIGGER event_log_no_delete")
    db.execute("DELETE FROM event_log")
    assert by_name(run_checks(db))["last_write"].detail == "no write recorded"
    assert not by_name(run_checks(db, max_age_hours=1))["last_write"].ok
