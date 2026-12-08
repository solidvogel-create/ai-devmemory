"""Regression tests for the findings of the external M1 code review.

M1-R01: links on ``memory.db`` must not join two projects.
M1-R02: ``init --force`` must not lose a write that is committed while it runs.
M1-R03: placing a file without hard-link support must not replace a competing file.
M1-R04: reads that belong together must see one state of the database.
"""

from __future__ import annotations

import errno
import os
from contextlib import closing
from pathlib import Path

import pytest

from ai_devmemory import exchange, paths, projects, repository
from ai_devmemory.errors import ConflictError, StorageError, ValidationError
from ai_devmemory.service import MemoryService
from tests.conftest import Ids, ServiceFactory, Ticker, connection_of

# --- M1-R01 ----------------------------------------------------------------------


def _titles(db_file: Path) -> list[str]:
    with closing(repository.connect(db_file)) as connection:
        return [str(row[0]) for row in connection.execute("SELECT title FROM entry ORDER BY seq")]


def test_database_behind_a_symbolic_link_is_refused(
    home: Path, make_service: ServiceFactory
) -> None:
    make_service("alpha").add_entry("task", "Only in alpha")
    link = home / "projects" / "beta" / paths.DB_NAME
    link.parent.mkdir(parents=True)
    try:
        link.symlink_to(paths.db_path(home, "alpha"))
    except OSError:
        pytest.skip("symbolic links are not available for this user")

    with pytest.raises(ValidationError, match="symbolic link"):
        projects.open_project(home, "beta")
    with pytest.raises(ValidationError, match="symbolic link"):
        projects.init_project(home, "beta", force=True, clock=Ticker(), new_id=Ids())
    assert _titles(paths.db_path(home, "alpha")) == ["Only in alpha"]


def test_database_shared_through_a_hard_link_is_refused(
    home: Path, make_service: ServiceFactory
) -> None:
    make_service("alpha").add_entry("task", "Only in alpha")
    shared = home / "projects" / "beta" / paths.DB_NAME
    shared.parent.mkdir(parents=True)
    try:
        os.link(paths.db_path(home, "alpha"), shared)
    except OSError:
        pytest.skip("hard links are not available on this file system")

    with pytest.raises(StorageError, match="belongs to project 'alpha'"):
        projects.open_project(home, "beta")


def test_database_copied_under_another_name_is_refused(
    home: Path, make_service: ServiceFactory
) -> None:
    connection_of(make_service("alpha")).close()
    copy = home / "projects" / "beta" / paths.DB_NAME
    copy.parent.mkdir(parents=True)
    copy.write_bytes(paths.db_path(home, "alpha").read_bytes())

    with pytest.raises(StorageError, match="belongs to project 'alpha'"):
        projects.open_project(home, "beta")


# --- M1-R02 ----------------------------------------------------------------------


def test_force_init_keeps_a_write_committed_while_it_runs(
    home: Path, make_service: ServiceFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    other = make_service()  # stays open, like a second process that is still running
    name_backup = projects.unused_backup_path

    def write_then_name(db_file: Path, timestamp: str) -> Path:
        # Runs after the old database was checkpointed and before it is moved away.
        other.add_entry("task", "Late write")
        return name_backup(db_file, timestamp)

    monkeypatch.setattr(projects, "unused_backup_path", write_then_name)
    db_file = paths.db_path(home, "demo")
    try:
        _, backup = projects.init_project(home, "demo", force=True, clock=Ticker(), new_id=Ids())
    except ConflictError as error:
        # Windows cannot move a file that is open elsewhere: nothing was replaced.
        assert "in use" in str(error)
        kept = db_file
    else:
        assert backup is not None
        kept = backup
        assert _titles(db_file) == []
    assert _titles(kept) == ["Late write"]
    assert list(db_file.parent.glob("*.tmp")) == []


# --- M1-R03 ----------------------------------------------------------------------


def test_move_without_hard_links_never_replaces_a_competing_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "final.txt"
    temporary = tmp_path / "mine.tmp"
    temporary.write_text("mine", encoding="utf-8")
    competitor_created: list[bool] = []

    def no_links(source: object, destination: object) -> None:
        raise OSError(errno.EPERM, "hard links are not supported here")

    def competing_create() -> None:
        """A second process that tries to create the same file at the last moment."""
        try:
            descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
        except FileExistsError:
            competitor_created.append(False)
            return
        os.write(descriptor, b"theirs")
        os.close(descriptor)
        competitor_created.append(True)

    real_rename, real_replace = os.rename, os.replace

    def rename(source: object, destination: object) -> None:
        competing_create()
        real_rename(source, destination)  # type: ignore[arg-type]

    def replace(source: object, destination: object) -> None:
        competing_create()
        real_replace(source, destination)  # type: ignore[arg-type]

    monkeypatch.setattr(os, "link", no_links)
    monkeypatch.setattr(os, "rename", rename)
    monkeypatch.setattr(os, "replace", replace)

    try:
        paths.move_into_place(temporary, target, overwrite=False)
    except FileExistsError:
        moved = False
    else:
        moved = True

    assert competitor_created in ([True], [False])
    if competitor_created == [True]:
        assert (moved, target.read_text(encoding="utf-8")) == (False, "theirs")
    else:
        assert (moved, target.read_text(encoding="utf-8")) == (True, "mine")


def test_move_without_hard_links_refuses_an_existing_target(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "final.txt"
    target.write_text("theirs", encoding="utf-8")
    temporary = tmp_path / "mine.tmp"
    temporary.write_text("mine", encoding="utf-8")

    def no_links(source: object, destination: object) -> None:
        raise OSError(errno.EPERM, "hard links are not supported here")

    monkeypatch.setattr(os, "link", no_links)
    with pytest.raises(FileExistsError):
        paths.move_into_place(temporary, target, overwrite=False)
    assert target.read_text(encoding="utf-8") == "theirs"
    assert temporary.read_text(encoding="utf-8") == "mine"


def test_move_without_hard_links_leaves_no_placeholder_when_it_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "final.txt"
    temporary = tmp_path / "mine.tmp"
    temporary.write_text("mine", encoding="utf-8")

    def fail(source: object, destination: object) -> None:
        raise OSError(errno.EIO, "simulated failure")

    monkeypatch.setattr(os, "link", fail)
    monkeypatch.setattr(os, "replace", fail)
    with pytest.raises(OSError, match="simulated failure"):
        paths.move_into_place(temporary, target, overwrite=False)
    assert not target.exists()
    assert temporary.read_text(encoding="utf-8") == "mine"


# --- M1-R04 ----------------------------------------------------------------------


def _second_writer(home: Path, request: pytest.FixtureRequest) -> MemoryService:
    connection = projects.open_project(home, "demo")
    request.addfinalizer(connection.close)
    return MemoryService(connection, actor="second", clock=Ticker(), new_id=Ids())


def test_export_is_one_snapshot_while_another_process_writes(
    home: Path,
    service: MemoryService,
    request: pytest.FixtureRequest,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entry = service.add_entry("task", "Draft")
    writer = _second_writer(home, request)
    query_entries = repository.query_entries

    def query_then_write(*args: object, **kwargs: object) -> object:
        result = query_entries(*args, **kwargs)  # type: ignore[arg-type]
        writer.update_entry(entry.id, title="Final")  # lands between two reads of the export
        return result

    monkeypatch.setattr(repository, "query_entries", query_then_write)
    data = exchange.export_data(connection_of(service))

    exported = data["entries"][0]
    newest = max(r["version"] for r in data["revisions"] if r["entry_id"] == entry.id)
    assert exported["version"] == newest
    assert data["revisions"][-1]["snapshot"]["title"] == exported["title"]
    assert len(data["events"]) == 1 + newest  # init plus one event per version


def test_entry_and_its_tags_come_from_one_snapshot(
    home: Path,
    service: MemoryService,
    request: pytest.FixtureRequest,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entry = service.add_entry("task", "Draft", tags=["old"])
    writer = _second_writer(home, request)
    tags_for = repository.tags_for
    written: list[bool] = []

    def write_then_read_tags(*args: object, **kwargs: object) -> object:
        if args[0] is connection_of(service) and not written:
            written.append(True)
            writer.update_entry(entry.id, tags=["new"])  # lands between the row and its tags
        return tags_for(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(repository, "tags_for", write_then_read_tags)
    listed = service.list_entries()[0]
    assert (listed.version, listed.tags) == (1, ("old",))


def test_history_belongs_to_the_entry_state_that_was_read(
    home: Path,
    service: MemoryService,
    request: pytest.FixtureRequest,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entry = service.add_entry("task", "Draft")
    writer = _second_writer(home, request)
    fetch_revisions = repository.fetch_revisions

    def write_then_fetch(*args: object, **kwargs: object) -> object:
        writer.update_entry(entry.id, title="Final")
        return fetch_revisions(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(repository, "fetch_revisions", write_then_fetch)
    assert [row["version"] for row in service.history(entry.id)] == [1]


def test_reads_inside_a_write_transaction_still_work(service: MemoryService) -> None:
    entry = service.add_entry("task", "Draft")
    assert service.update_entry(entry.id, title="Final").version == 2
    assert service.get_entry(entry.id).title == "Final"
    assert not connection_of(service).in_transaction
