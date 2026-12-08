"""Validates schema v1 against real SQLite (AC-M0-07, AC-M1-01).

These tests prove that the documented constraints are enforced by the database layer
itself, independent of the application-level validation. All values are synthetic.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from ai_devmemory.schema import FTS_SCHEMA, MIGRATIONS, SCHEMA_VERSION, load_schema

TS = "2026-01-31T12:00:00Z"
SHA = "a" * 64


def add_entry(
    db: sqlite3.Connection,
    entry_id: str,
    *,
    kind: str = "decision",
    title: str = "Use synthetic fixtures",
    body: str = "Example body",
    status: str = "accepted",
) -> None:
    db.execute(
        "INSERT INTO entry (id, kind, title, body, status, created_at, updated_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (entry_id, kind, title, body, status, TS, TS),
    )


def test_schema_version_recorded(db: sqlite3.Connection) -> None:
    row = db.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
    assert row == ("1",)
    assert SCHEMA_VERSION == 1
    assert MIGRATIONS == ((1, "v1.sql"),)


def test_core_schema_works_without_fts() -> None:
    """The FTS index is a separate, optional script (ADR-0015)."""
    connection = sqlite3.connect(":memory:")
    try:
        connection.executescript(load_schema())
        names = {r[0] for r in connection.execute("SELECT name FROM sqlite_master")}
        assert "entry" in names
        assert "entry_fts" not in names
        add_entry(connection, "id-1")
    finally:
        connection.close()


def test_expected_tables_exist(db: sqlite3.Connection) -> None:
    names = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    expected = {
        "meta",
        "project",
        "session",
        "entry",
        "entry_tag",
        "entry_link",
        "entry_anchor",
        "entry_revision",
        "event_log",
        "entry_fts",
    }
    assert expected <= names


@pytest.mark.parametrize(
    "kind",
    ["requirement", "decision", "task", "bug", "rule", "dependency", "status", "handoff", "note"],
)
def test_all_documented_kinds_accepted(db: sqlite3.Connection, kind: str) -> None:
    add_entry(db, f"id-{kind}", kind=kind, status="active")


def test_unknown_kind_rejected(db: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        add_entry(db, "id-1", kind="instruction")


def test_unknown_status_rejected(db: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        add_entry(db, "id-1", status="whatever")


@pytest.mark.parametrize(("title", "body"), [("", "x"), ("t" * 201, "x"), ("ok", "b" * 65537)])
def test_size_limits_enforced(db: sqlite3.Connection, title: str, body: str) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        add_entry(db, "id-1", title=title, body=body)


def test_size_limit_boundary_accepted(db: sqlite3.Connection) -> None:
    add_entry(db, "id-1", title="t" * 200, body="b" * 65536)


@pytest.mark.parametrize("slug", ["Upper", "has space", "../escape", "a" * 65, "", "semi;colon"])
def test_invalid_project_slug_rejected(db: sqlite3.Connection, slug: str) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "INSERT INTO project (id, slug, name, created_at, updated_at) VALUES (?,?,?,?,?)",
            ("p1", slug, "Demo", TS, TS),
        )


def test_valid_project_slug_accepted(db: sqlite3.Connection) -> None:
    db.execute(
        "INSERT INTO project (id, slug, name, created_at, updated_at) VALUES (?,?,?,?,?)",
        ("p1", "demo-project-2", "Demo", TS, TS),
    )


@pytest.mark.parametrize(
    "path",
    ["/etc/passwd", "../secret.txt", "src/../../x", "C:/Windows/x", "src\\win.py", ""],
)
def test_anchor_path_traversal_rejected(db: sqlite3.Connection, path: str) -> None:
    add_entry(db, "id-1")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "INSERT INTO entry_anchor (entry_id, path, sha256, captured_at) VALUES (?,?,?,?)",
            ("id-1", path, SHA, TS),
        )


@pytest.mark.parametrize("path", ["src/demo/module.py", "notes/file..txt", "a..b/c.py", "..hidden"])
def test_anchor_relative_path_and_hash_accepted(db: sqlite3.Connection, path: str) -> None:
    """Dots inside a name are fine; only whole ".." segments are traversal (OI-17)."""
    add_entry(db, "id-1")
    db.execute(
        "INSERT INTO entry_anchor (entry_id, path, sha256, captured_at) VALUES (?,?,?,?)",
        ("id-1", path, SHA, TS),
    )


@pytest.mark.parametrize("digest", ["A" * 64, "a" * 63, "g" * 64])
def test_anchor_invalid_hash_rejected(db: sqlite3.Connection, digest: str) -> None:
    add_entry(db, "id-1")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "INSERT INTO entry_anchor (entry_id, path, sha256, captured_at) VALUES (?,?,?,?)",
            ("id-1", "src/a.py", digest, TS),
        )


def test_revision_history_is_append_only(db: sqlite3.Connection) -> None:
    add_entry(db, "id-1")
    snapshot = json.dumps({"title": "Use synthetic fixtures", "version": 1})
    db.execute(
        "INSERT INTO entry_revision (entry_id, version, snapshot, changed_at) VALUES (?,?,?,?)",
        ("id-1", 1, snapshot, TS),
    )
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        db.execute("UPDATE entry_revision SET change_note = 'tampered'")
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        db.execute("DELETE FROM entry_revision")


def test_revision_snapshot_must_be_json(db: sqlite3.Connection) -> None:
    add_entry(db, "id-1")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "INSERT INTO entry_revision (entry_id, version, snapshot, changed_at) VALUES (?,?,?,?)",
            ("id-1", 1, "not json", TS),
        )


def test_event_log_is_append_only(db: sqlite3.Connection) -> None:
    db.execute(
        "INSERT INTO event_log (at, actor, action) VALUES (?, ?, ?)", (TS, "test-client", "create")
    )
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        db.execute("UPDATE event_log SET actor = 'someone-else'")
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        db.execute("DELETE FROM event_log")


@pytest.mark.parametrize("action", ["", "Create", "drop table", "x" * 31, "create;"])
def test_event_action_shape_enforced(db: sqlite3.Connection, action: str) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "INSERT INTO event_log (at, actor, action) VALUES (?, ?, ?)",
            (TS, "test-client", action),
        )


@pytest.mark.parametrize("verb", ["INSERT OR REPLACE", "REPLACE", "INSERT OR IGNORE", "INSERT"])
def test_history_cannot_be_overwritten_by_conflict_clauses(
    db: sqlite3.Connection, verb: str
) -> None:
    """REPLACE deletes without firing DELETE triggers; the history must still hold."""
    add_entry(db, "id-1")
    db.execute(
        "INSERT INTO entry_revision (entry_id, version, snapshot, changed_at) VALUES (?,?,?,?)",
        ("id-1", 1, json.dumps({"title": "original"}), TS),
    )
    db.execute(
        "INSERT INTO event_log (at, actor, action) VALUES (?, ?, ?)", (TS, "original", "create")
    )
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            f"{verb} INTO entry_revision (entry_id, version, snapshot, changed_at)"
            " VALUES (?,?,?,?)",
            ("id-1", 1, json.dumps({"title": "tampered"}), TS),
        )
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            f"{verb} INTO event_log (seq, at, actor, action) VALUES (1, ?, ?, ?)",
            (TS, "tampered", "create"),
        )
    assert db.execute("SELECT snapshot FROM entry_revision").fetchall() == [
        (json.dumps({"title": "original"}),)
    ]
    assert db.execute("SELECT seq, actor FROM event_log").fetchall() == [(1, "original")]


def test_history_still_accepts_new_rows(db: sqlite3.Connection) -> None:
    add_entry(db, "id-1")
    for version in (1, 2, 3):
        db.execute(
            "INSERT INTO entry_revision (entry_id, version, snapshot, changed_at) VALUES (?,?,?,?)",
            ("id-1", version, "{}", TS),
        )
        db.execute(
            "INSERT INTO event_log (at, actor, action) VALUES (?, ?, ?)", (TS, "a", "update")
        )
    assert db.execute("SELECT count(*) FROM entry_revision").fetchone() == (3,)
    assert [row[0] for row in db.execute("SELECT seq FROM event_log")] == [1, 2, 3]


@pytest.mark.parametrize("verb", ["INSERT", "INSERT OR REPLACE", "INSERT OR IGNORE"])
@pytest.mark.parametrize("second_id", ["p1", "p2"])
def test_database_holds_exactly_one_project(
    db: sqlite3.Connection, verb: str, second_id: str
) -> None:
    insert = " INTO project (id, slug, name, created_at, updated_at) VALUES (?,?,?,?,?)"
    db.execute("INSERT" + insert, ("p1", "first", "First", TS, TS))
    with pytest.raises(sqlite3.IntegrityError, match="exactly one project"):
        db.execute(verb + insert, (second_id, "second", "Second", TS, TS))
    assert db.execute("SELECT id, slug FROM project").fetchall() == [("p1", "first")]


def test_self_link_rejected(db: sqlite3.Connection) -> None:
    add_entry(db, "id-1")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO entry_link VALUES ('id-1', 'id-1', 'relates_to')")


def test_link_to_missing_entry_rejected(db: sqlite3.Connection) -> None:
    add_entry(db, "id-1")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO entry_link VALUES ('id-1', 'missing', 'supersedes')")


def test_tag_format_enforced(db: sqlite3.Connection) -> None:
    add_entry(db, "id-1")
    db.execute("INSERT INTO entry_tag VALUES ('id-1', 'security')")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO entry_tag VALUES ('id-1', 'Has Space')")


def test_fts_index_follows_insert_update_delete(db: sqlite3.Connection) -> None:
    add_entry(db, "id-1", title="Parser handles unicode", body="Synthetic Zebra note")

    def hits(term: str) -> list[str]:
        rows = db.execute(
            "SELECT e.id FROM entry_fts JOIN entry e ON e.seq = entry_fts.rowid"
            " WHERE entry_fts MATCH ?",
            (term,),
        )
        return [r[0] for r in rows]

    assert hits("zebra") == ["id-1"]
    db.execute("UPDATE entry SET body = 'Synthetic Giraffe note' WHERE id = 'id-1'")
    assert hits("zebra") == []
    assert hits("giraffe") == ["id-1"]
    db.execute("DELETE FROM entry WHERE id = 'id-1'")
    assert hits("giraffe") == []


def test_fts_survives_vacuum(tmp_path: Path) -> None:
    """VACUUM must not desynchronise the external-content FTS index (ADR-0003)."""
    path = tmp_path / "vacuum.db"
    connection = sqlite3.connect(path)
    try:
        connection.executescript(load_schema())
        connection.executescript(load_schema(FTS_SCHEMA))
        for i in range(5):
            add_entry(connection, f"id-{i}", title=f"Entry {i}", body=f"marker{i}")
        connection.execute("DELETE FROM entry WHERE id IN ('id-0', 'id-2')")
        connection.commit()
        connection.execute("VACUUM")
        row = connection.execute(
            "SELECT e.id FROM entry_fts JOIN entry e ON e.seq = entry_fts.rowid"
            " WHERE entry_fts MATCH 'marker3'"
        ).fetchall()
        assert row == [("id-3",)]
        connection.execute("INSERT INTO entry_fts(entry_fts, rank) VALUES ('integrity-check', 1)")
    finally:
        connection.close()


def test_parameterized_query_treats_input_as_data(db: sqlite3.Connection) -> None:
    hostile = "x'); DROP TABLE entry; --"
    add_entry(db, "id-1", title=hostile)
    assert db.execute("SELECT title FROM entry WHERE title = ?", (hostile,)).fetchone() == (
        hostile,
    )
    assert db.execute("SELECT count(*) FROM entry").fetchone() == (1,)


def test_load_schema_rejects_path_components() -> None:
    for name in ["../pyproject.toml", "sub/v1.sql", "..\\x.sql", "v1_draft.txt"]:
        with pytest.raises(ValueError, match="invalid schema name"):
            load_schema(name)
