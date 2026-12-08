"""Project lifecycle: create, open, list, start over (AC-M1-01)."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from ai_devmemory import projects, repository
from ai_devmemory.errors import ConflictError, NotFoundError, StorageError, ValidationError
from ai_devmemory.service import MemoryService
from tests.conftest import Ids, ServiceFactory, Ticker, connection_of


def test_init_creates_database_with_schema_v1(home: Path) -> None:
    db_file, backup = projects.init_project(home, "demo", clock=Ticker(), new_id=Ids())
    assert db_file == home / "projects" / "demo" / "memory.db"
    assert db_file.is_file()
    assert backup is None
    with closing(projects.open_project(home, "demo")) as connection:
        assert repository.schema_version(connection) == 1
        project = repository.fetch_project(connection)
        assert (project.slug, project.name, project.description) == ("demo", "demo", "")
        events = connection.execute("SELECT actor, action, detail FROM event_log").fetchall()
        assert [tuple(row) for row in events] == [("cli", "init", "demo")]
        assert connection.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_init_leaves_no_temporary_file(home: Path) -> None:
    db_file, _ = projects.init_project(home, "demo")
    assert sorted(p.name for p in db_file.parent.iterdir() if "tmp" in p.name) == []


def test_init_refuses_existing_project(home: Path) -> None:
    projects.init_project(home, "demo")
    with pytest.raises(ConflictError, match="already exists"):
        projects.init_project(home, "demo")


@pytest.mark.parametrize("slug", ["../escape", "Upper", "", "nul", "a/b"])
def test_init_rejects_invalid_slug_without_touching_disk(home: Path, slug: str) -> None:
    with pytest.raises(ValidationError):
        projects.init_project(home, slug)
    assert not home.exists()


def test_init_rejects_invalid_name_and_actor(home: Path) -> None:
    with pytest.raises(ValidationError):
        projects.init_project(home, "demo", "bad\nname")
    with pytest.raises(ValidationError):
        projects.init_project(home, "demo", actor="")
    assert not home.exists()


def test_force_keeps_the_old_database_as_backup(make_service: ServiceFactory, home: Path) -> None:
    service = make_service()
    service.add_entry("note", "Old content")
    connection_of(service).close()

    db_file, backup = projects.init_project(home, "demo", force=True, clock=Ticker(), new_id=Ids())
    assert backup is not None
    assert backup.parent == db_file.parent
    assert backup.name.startswith("memory.db.bak-")
    with closing(repository.connect(backup, wal=False)) as old:
        assert old.execute("SELECT title FROM entry").fetchall()[0][0] == "Old content"
    with closing(projects.open_project(home, "demo")) as new:
        assert new.execute("SELECT count(*) FROM entry").fetchone()[0] == 0

    # A second restart at the same clock time must not overwrite the first backup.
    _, second = projects.init_project(home, "demo", force=True, clock=Ticker(), new_id=Ids())
    assert second is not None
    assert second != backup
    assert backup.is_file()


def test_force_preserves_an_unreadable_database(home: Path) -> None:
    db_file, _ = projects.init_project(home, "demo")
    garbage = b"this is not a database" * 100
    db_file.write_bytes(garbage)
    _, backup = projects.init_project(home, "demo", force=True)
    assert backup is not None
    assert backup.read_bytes() == garbage


def test_failed_restart_keeps_the_existing_project(
    make_service: ServiceFactory, home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = make_service()
    service.add_entry("note", "Must survive")
    connection_of(service).close()

    def broken(*args: object, **kwargs: object) -> None:
        raise sqlite3.OperationalError("disk full (simulated)")

    monkeypatch.setattr(repository, "insert_event", broken)
    with pytest.raises(sqlite3.OperationalError):
        projects.init_project(home, "demo", force=True)
    monkeypatch.undo()

    assert sorted(p.name for p in (home / "projects" / "demo").iterdir()) == ["memory.db"]
    with closing(projects.open_project(home, "demo")) as connection:
        assert connection.execute("SELECT title FROM entry").fetchone()[0] == "Must survive"


def test_restart_while_another_connection_is_open_loses_nothing(
    make_service: ServiceFactory, home: Path
) -> None:
    """A reader blocks the WAL checkpoint; the committed data must reach the backup."""
    service = make_service()
    service.add_entry("note", "Only in the write-ahead log")
    reader = connection_of(service)
    reader.execute("BEGIN")
    reader.execute("SELECT count(*) FROM entry").fetchone()
    try:
        _, backup = projects.init_project(home, "demo", force=True)
    except ConflictError:
        # Windows refuses to move a file that is open elsewhere: nothing was changed.
        reader.execute("ROLLBACK")
        assert service.list_entries()[0].title == "Only in the write-ahead log"
        return
    reader.execute("ROLLBACK")
    reader.close()
    assert backup is not None
    with closing(repository.connect(backup)) as old:
        assert old.execute("SELECT title FROM entry").fetchone()[0] == (
            "Only in the write-ahead log"
        )


def test_project_created_by_another_process_is_not_replaced(home: Path) -> None:
    """Two concurrent ``init`` calls: the slower one must fail, not overwrite."""
    target = home / "projects" / "demo" / "memory.db"
    target.parent.mkdir(parents=True)

    def fill(connection: sqlite3.Connection) -> None:
        target.write_bytes(b"created by the other process")

    with pytest.raises(ConflictError, match="another process"):
        projects.build_database(target, fill, fts=False)
    assert target.read_bytes() == b"created by the other process"
    assert [p.name for p in target.parent.iterdir()] == ["memory.db"]


def test_open_missing_project(home: Path) -> None:
    with pytest.raises(NotFoundError, match="does not exist"):
        projects.open_project(home, "missing")


def test_open_refuses_database_from_a_newer_version(home: Path) -> None:
    db_file, _ = projects.init_project(home, "demo")
    with closing(sqlite3.connect(db_file)) as raw:
        raw.execute("UPDATE meta SET value = '99' WHERE key = 'schema_version'")
        raw.commit()
    with pytest.raises(StorageError, match="newer than this tool"):
        projects.open_project(home, "demo")


def test_open_reports_unreadable_schema_version(home: Path) -> None:
    db_file, _ = projects.init_project(home, "demo")
    with closing(sqlite3.connect(db_file)) as raw:
        raw.execute("UPDATE meta SET value = 'x' WHERE key = 'schema_version'")
        raw.commit()
    with pytest.raises(StorageError, match="no readable schema version"):
        projects.open_project(home, "demo")


def test_fts_can_be_switched_off(
    home: Path, make_service: ServiceFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    without = make_service("plain", fts=False)
    assert not repository.has_fts(connection_of(without))
    monkeypatch.setenv("AI_DEVMEMORY_DISABLE_FTS", "1")
    assert projects.fts_wanted() is False
    projects.init_project(home, "env-off")
    with closing(projects.open_project(home, "env-off")) as connection:
        assert not repository.has_fts(connection)


def test_sqlite_build_without_fts5_is_fully_usable(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Simulates a SQLite build that lacks FTS5: the capability probe reports "no"."""
    monkeypatch.setattr(projects, "sqlite_supports", lambda statement: False)
    assert projects.fts_wanted() is False
    projects.init_project(home, "plain")
    with closing(projects.open_project(home, "plain")) as connection:
        assert not repository.has_fts(connection)
        service = MemoryService(connection)
        entry = service.add_entry("note", "Stored without index", "zebra")
        service.update_entry(entry.id, body="giraffe")
        hits = service.search("giraffe")
        assert [(hit.engine, hit.entry.id) for hit in hits] == [("like", entry.id)]
        assert service.search("zebra") == []


def test_fts_is_used_when_available(make_service: ServiceFactory) -> None:
    if not projects.fts_wanted():
        pytest.skip("this SQLite build has no FTS5")
    assert repository.has_fts(connection_of(make_service()))


def test_migrate_adds_the_index_to_an_existing_database(make_service: ServiceFactory) -> None:
    if not projects.fts_wanted():
        pytest.skip("this SQLite build has no FTS5")
    service = make_service(fts=False)
    entry = service.add_entry("note", "Indexed later", "zebra")
    repository.migrate(connection_of(service), fts=True)
    hits = service.search("zebra", engine="fts")
    assert [hit.entry.id for hit in hits] == [entry.id]


def test_build_database_failure_leaves_nothing_behind(home: Path) -> None:
    target = home / "projects" / "demo" / "memory.db"
    target.parent.mkdir(parents=True)

    def fill(connection: sqlite3.Connection) -> None:
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError, match="boom"):
        projects.build_database(target, fill, fts=False)
    assert list(target.parent.iterdir()) == []


def test_list_projects_ignores_foreign_directories(home: Path) -> None:
    assert projects.list_projects(home) == []
    projects.init_project(home, "beta")
    projects.init_project(home, "alpha")
    (home / "projects" / "Not A Project").mkdir()
    (home / "projects" / "empty").mkdir()
    (home / "projects" / "stray.txt").write_text("x", encoding="utf-8")
    assert projects.list_projects(home) == ["alpha", "beta"]


def test_service_reads_the_project(service: MemoryService) -> None:
    project = service.project()
    assert (project.slug, project.name, project.description) == (
        "demo",
        "Demo project",
        "Synthetic data.",
    )
    assert project.id == "00000001-0000-4000-8000-000000000000"


def test_database_without_project_row_is_a_storage_error(home: Path) -> None:
    db_file, _ = projects.init_project(home, "demo")
    with closing(sqlite3.connect(db_file)) as raw:
        raw.execute("DELETE FROM project")
        raw.commit()
    with pytest.raises(StorageError, match="no project record"):
        projects.open_project(home, "demo")
    db_file.replace(db_file.with_name("moved.db"))  # fails on Windows if a handle leaked
