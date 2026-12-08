"""Entry use cases: create, read, change, delete, restore (AC-M1-02)."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from ai_devmemory import models, projects, repository
from ai_devmemory.errors import ConflictError, NotFoundError, ValidationError
from ai_devmemory.service import MemoryService, entry_warnings, unique_strings
from tests.conftest import Ids, ServiceFactory, Ticker, connection_of


def counts(service: MemoryService) -> tuple[int, int, int]:
    """(entries, revisions, events) currently stored."""
    db = connection_of(service)
    return (
        db.execute("SELECT count(*) FROM entry").fetchone()[0],
        db.execute("SELECT count(*) FROM entry_revision").fetchone()[0],
        db.execute("SELECT count(*) FROM event_log").fetchone()[0],
    )


def events(service: MemoryService) -> list[tuple[str, str, str | None, str]]:
    rows = connection_of(service).execute(
        "SELECT actor, action, entry_id, detail FROM event_log ORDER BY seq"
    )
    return [tuple(row) for row in rows]


@pytest.mark.parametrize("kind", models.KINDS)
def test_add_every_kind_with_its_default_status(service: MemoryService, kind: str) -> None:
    entry = service.add_entry(kind, f"A {kind}", "Synthetic body")
    assert entry.kind == kind
    assert entry.status == models.STATUSES_BY_KIND[kind][0]
    assert (entry.version, entry.priority, entry.pinned, entry.author) == (1, 2, False, "tester")
    assert entry.created_at == entry.updated_at
    assert service.get_entry(entry.id) == entry
    assert counts(service) == (1, 1, 2)  # the init event plus the create event
    assert events(service)[-1] == ("tester", "create", entry.id, kind)


def test_add_with_all_fields(service: MemoryService) -> None:
    entry = service.add_entry(
        "task",
        "Write tests",
        "Line one\r\nLine two",
        status="in_progress",
        priority=0,
        pinned=True,
        category="quality",
        tags=["testing", "ci", "testing"],
        review_after="2026-06-30T00:00:00Z",
    )
    stored = service.get_entry(entry.id)
    assert stored.body == "Line one\nLine two"
    assert stored.tags == ("ci", "testing")
    assert (stored.status, stored.priority, stored.pinned, stored.category) == (
        "in_progress",
        0,
        True,
        "quality",
    )
    assert stored.review_after == "2026-06-30T00:00:00Z"


@pytest.mark.parametrize(
    "arguments",
    [
        {"kind": "instruction", "title": "x"},
        {"kind": "note", "title": ""},
        {"kind": "note", "title": "x" * 201},
        {"kind": "note", "title": "two\nlines"},
        {"kind": "note", "title": "x", "body": "b" * 65537},
        {"kind": "note", "title": "x", "status": "open"},
        {"kind": "task", "title": "x", "status": "accepted"},
        {"kind": "note", "title": "x", "priority": 9},
        {"kind": "note", "title": "x", "tags": ["Bad Tag"]},
        {"kind": "note", "title": "x", "category": "c" * 51},
        {"kind": "note", "title": "x", "review_after": "tomorrow"},
    ],
)
def test_invalid_input_is_rejected_and_nothing_is_written(
    service: MemoryService, arguments: dict[str, object]
) -> None:
    before = counts(service)
    with pytest.raises(ValidationError):
        service.add_entry(**arguments)  # type: ignore[arg-type]
    assert counts(service) == before


def test_boundary_sizes_are_accepted(service: MemoryService) -> None:
    entry = service.add_entry("note", "t" * 200, "b" * 65536)
    assert len(service.get_entry(entry.id).body) == 65536


def test_update_writes_revision_and_event(service: MemoryService) -> None:
    entry = service.add_entry("decision", "Use SQLite", "Local file", tags=["storage"])
    updated = service.update_entry(
        entry.id, status="accepted", title="Use SQLite with FTS5", note="agreed in review"
    )
    assert (updated.version, updated.status, updated.title) == (
        2,
        "accepted",
        "Use SQLite with FTS5",
    )
    assert updated.updated_at > entry.updated_at
    assert updated.created_at == entry.created_at
    assert service.get_entry(entry.id) == updated
    assert counts(service) == (1, 2, 3)
    assert events(service)[-1] == ("tester", "update", entry.id, "status, title")

    history = service.history(entry.id)
    assert [row["version"] for row in history] == [1, 2]
    assert [row["change_note"] for row in history] == ["created", "agreed in review"]
    assert json.loads(history[0]["snapshot"])["title"] == "Use SQLite"
    assert json.loads(history[1]["snapshot"]) == updated.to_dict()


def test_update_every_mutable_field(service: MemoryService) -> None:
    entry = service.add_entry("task", "Old", "old body", tags=["a", "b"])
    updated = service.update_entry(
        entry.id,
        title="New",
        body="new body",
        status="blocked",
        priority=1,
        pinned=True,
        category="ops",
        add_tags=["c"],
        remove_tags=["a"],
        review_after="2026-12-31T00:00:00Z",
        verified=True,
    )
    assert (updated.title, updated.body, updated.status, updated.priority) == (
        "New",
        "new body",
        "blocked",
        1,
    )
    assert (updated.pinned, updated.category, updated.tags) == (True, "ops", ("b", "c"))
    assert updated.review_after == "2026-12-31T00:00:00Z"
    assert updated.verified_at == updated.updated_at

    replaced = service.update_entry(entry.id, tags=["x"], clear_review_after=True, pinned=False)
    assert (replaced.tags, replaced.review_after, replaced.pinned) == (("x",), None, False)
    assert replaced.version == 3


def test_update_without_change_is_refused(service: MemoryService) -> None:
    entry = service.add_entry("note", "Same", tags=["a"])
    before = counts(service)
    with pytest.raises(ValidationError, match="nothing to update"):
        service.update_entry(entry.id, title="Same", add_tags=["a"])
    assert counts(service) == before


def test_update_validates_status_against_the_kind(service: MemoryService) -> None:
    entry = service.add_entry("note", "A note")
    with pytest.raises(ValidationError, match="not valid for kind"):
        service.update_entry(entry.id, status="done")
    assert service.get_entry(entry.id).version == 1


def test_expected_version_guards_against_lost_updates(service: MemoryService) -> None:
    entry = service.add_entry("note", "Shared")
    service.update_entry(entry.id, title="First writer", expect_version=1)
    with pytest.raises(ConflictError, match="is at version 2, expected 1"):
        service.update_entry(entry.id, title="Second writer", expect_version=1)
    with pytest.raises(ConflictError):
        service.delete_entry(entry.id, expect_version=1)
    assert service.get_entry(entry.id).title == "First writer"


def test_stale_write_is_detected_in_the_database(service: MemoryService) -> None:
    entry = service.add_entry("note", "Shared")
    with pytest.raises(ConflictError, match="changed concurrently"):
        repository.update_entry(connection_of(service), entry, expected_version=7)


def test_two_connections_see_each_other(service: MemoryService, home: Path) -> None:
    entry = service.add_entry("note", "Shared")
    other_connection = projects.open_project(home, "demo")
    try:
        other = MemoryService(other_connection, actor="second", clock=Ticker(), new_id=Ids())
        other.update_entry(entry.id, title="Changed elsewhere")
    finally:
        other_connection.close()
    with pytest.raises(ConflictError):
        service.update_entry(entry.id, title="Mine", expect_version=entry.version)
    assert service.get_entry(entry.id).title == "Changed elsewhere"


def test_soft_delete_and_restore(service: MemoryService) -> None:
    entry = service.add_entry("bug", "Crash on start")
    deleted = service.delete_entry(entry.id)
    assert deleted.deleted_at is not None
    assert deleted.version == 2
    with pytest.raises(NotFoundError):
        service.get_entry(entry.id)
    assert service.get_entry(entry.id, include_deleted=True) == deleted
    assert service.list_entries() == []
    assert service.list_entries(include_deleted=True) == [deleted]
    assert counts(service) == (1, 2, 3)  # the row and its history stay
    with pytest.raises(ConflictError, match="already deleted"):
        service.delete_entry(entry.id)

    restored = service.restore_entry(entry.id)
    assert (restored.deleted_at, restored.version) == (None, 3)
    assert service.list_entries() == [restored]
    with pytest.raises(ConflictError, match="not deleted"):
        service.restore_entry(entry.id)
    assert [event[1] for event in events(service)] == ["init", "create", "delete", "restore"]
    assert [row["change_note"] for row in service.history(entry.id)] == [
        "created",
        "deleted",
        "restored",
    ]


def test_deleted_entries_cannot_be_updated(service: MemoryService) -> None:
    entry = service.add_entry("note", "Gone")
    service.delete_entry(entry.id)
    with pytest.raises(NotFoundError):
        service.update_entry(entry.id, title="Back?")


def test_lookup_by_prefix(service: MemoryService) -> None:
    first = service.add_entry("note", "First")
    service.add_entry("note", "Second")
    assert service.get_entry(first.id[:8]) == first
    assert service.get_entry(first.id[:13]) == first
    with pytest.raises(NotFoundError, match="no entry with id"):
        service.get_entry("deadbeef")
    with pytest.raises(NotFoundError):
        service.get_entry("deadbeef-0000-4000-8000-000000000000")
    for bad in ["0000000", "", "0000000%", "0000000_", "' OR 1=1 --"]:
        with pytest.raises(ValidationError):
            service.get_entry(bad)


def test_ambiguous_prefix_is_a_conflict(home: Path) -> None:
    projects.init_project(home, "demo")
    connection = projects.open_project(home, "demo")
    try:
        ids = iter(["aaaaaaaa-0000-4000-8000-000000000001", "aaaaaaaa-0000-4000-8000-000000000002"])
        service = MemoryService(connection, new_id=lambda: next(ids))
        service.add_entry("note", "One")
        service.add_entry("note", "Two")
        with pytest.raises(ConflictError, match="ambiguous"):
            service.get_entry("aaaaaaaa")
        assert service.get_entry("aaaaaaaa-0000-4000-8000-000000000002").title == "Two"
    finally:
        connection.close()


def test_duplicate_id_is_rejected_by_the_database(home: Path) -> None:
    projects.init_project(home, "demo")
    connection = projects.open_project(home, "demo")
    try:
        service = MemoryService(connection, new_id=lambda: "aaaaaaaa-0000-4000-8000-000000000001")
        service.add_entry("note", "One")
        with pytest.raises(sqlite3.IntegrityError):
            service.add_entry("note", "Two")
        assert connection.execute("SELECT count(*) FROM entry").fetchone()[0] == 1
        assert connection.execute("SELECT count(*) FROM event_log").fetchone()[0] == 2
    finally:
        connection.close()


def test_list_filters_and_order(service: MemoryService) -> None:
    task = service.add_entry("task", "Task", tags=["a", "b"])
    bug = service.add_entry("bug", "Bug", tags=["a"])
    note = service.add_entry("note", "Note")
    done = service.update_entry(task.id, status="done")

    assert [e.id for e in service.list_entries()] == [done.id, note.id, bug.id]
    assert [e.id for e in service.list_entries(kinds=["bug", "note"])] == [note.id, bug.id]
    assert [e.id for e in service.list_entries(statuses=["done"])] == [task.id]
    assert [e.id for e in service.list_entries(statuses=["open", "active"])] == [note.id, bug.id]
    assert [e.id for e in service.list_entries(tags=["a"])] == [task.id, bug.id]
    assert [e.id for e in service.list_entries(tags=["a", "b"])] == [task.id]
    assert [e.id for e in service.list_entries(limit=1)] == [task.id]
    assert service.list_entries(kinds=["rule"]) == []


@pytest.mark.parametrize(
    "arguments",
    [
        {"kinds": ["nope"]},
        {"statuses": ["nope"]},
        {"tags": ["Bad Tag"]},
        {"limit": 0},
        {"limit": 1001},
        {"limit": True},
    ],
)
def test_list_rejects_invalid_filters(service: MemoryService, arguments: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        service.list_entries(**arguments)  # type: ignore[arg-type]


def test_failed_write_rolls_back_completely(
    service: MemoryService, monkeypatch: pytest.MonkeyPatch
) -> None:
    entry = service.add_entry("note", "Stable")
    before = counts(service)

    def broken(*args: object, **kwargs: object) -> None:
        raise sqlite3.OperationalError("disk full (simulated)")

    monkeypatch.setattr(repository, "insert_event", broken)
    with pytest.raises(sqlite3.OperationalError):
        service.add_entry("note", "Never stored")
    with pytest.raises(sqlite3.OperationalError):
        service.update_entry(entry.id, title="Never changed")
    with pytest.raises(sqlite3.OperationalError):
        service.delete_entry(entry.id)
    monkeypatch.undo()

    assert counts(service) == before
    assert service.get_entry(entry.id) == entry
    assert not connection_of(service).in_transaction


def test_actor_is_recorded_and_validated(make_service: ServiceFactory) -> None:
    service = make_service()
    entry = service.add_entry("note", "By tester")
    assert entry.author == "tester"
    assert service.history(entry.id)[0]["changed_by"] == "tester"
    with pytest.raises(ValidationError):
        MemoryService(connection_of(service), actor="")
    with pytest.raises(ValidationError):
        MemoryService(connection_of(service), actor="bad\nactor")


def test_note_is_validated_before_any_write(service: MemoryService) -> None:
    entry = service.add_entry("note", "Title")
    with pytest.raises(ValidationError):
        service.update_entry(entry.id, title="Other", note="n" * 1001)
    assert service.get_entry(entry.id).version == 1


def test_entry_warnings_flag_credentials(service: MemoryService) -> None:
    secret = "gh" + "p_" + "a" * 36  # assembled so that no token-shaped text is committed
    risky = service.add_entry("note", "Deploy notes", f"token {secret}")
    warnings = entry_warnings(risky)
    assert len(warnings) == 1
    assert "GitHub token" in warnings[0]
    assert secret not in warnings[0]
    assert entry_warnings(service.add_entry("note", "Harmless")) == []


def test_unique_strings_keeps_order() -> None:
    assert unique_strings(["b", "a", "b"]) == ["b", "a"]
    assert unique_strings(None) == []
