"""Project lifecycle: create, open and list project databases."""

from __future__ import annotations

import os
import sqlite3
import uuid
from collections.abc import Callable
from contextlib import closing, suppress
from pathlib import Path

from ai_devmemory import models, paths, repository
from ai_devmemory.environment import sqlite_supports
from ai_devmemory.errors import ConflictError, NotFoundError, StorageError
from ai_devmemory.models import Project
from ai_devmemory.validation import clean_text, utc_now

ENV_DISABLE_FTS = "AI_DEVMEMORY_DISABLE_FTS"


def fts_wanted() -> bool:
    """FTS5 is used when SQLite offers it and the user did not switch it off."""
    if os.environ.get(ENV_DISABLE_FTS, "") == "1":
        return False
    return sqlite_supports("CREATE VIRTUAL TABLE probe USING fts5(body)")


def _restrict(path: Path, mode: int) -> None:
    """Limit access to the owner where the OS supports POSIX permissions."""
    if os.name == "posix":
        path.chmod(mode)


def unused_backup_path(db_file: Path, timestamp: str) -> Path:
    stamp = timestamp.replace("-", "").replace(":", "")
    candidate = db_file.with_name(f"{db_file.name}.bak-{stamp}")
    counter = 1
    while candidate.exists():
        counter += 1
        candidate = db_file.with_name(f"{db_file.name}.bak-{stamp}-{counter}")
    return candidate


def set_aside_existing(db_file: Path, timestamp: str) -> Path:
    """Move an existing database out of the way; nothing is ever deleted."""
    # An unreadable file is kept exactly as it is.
    with suppress(sqlite3.Error), closing(repository.connect(db_file)) as connection:
        connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    backup = unused_backup_path(db_file, timestamp)
    try:
        db_file.replace(backup)
    except PermissionError:
        raise ConflictError(
            f"{db_file} cannot be moved aside: it is in use by another process or not"
            " writable; nothing was changed"
        ) from None
    # A -wal file that still exists can hold commits made after the checkpoint (another
    # process has the database open). It always travels with its database, never deleted.
    for suffix in ("-wal", "-shm"):
        side_file = db_file.with_name(db_file.name + suffix)
        if side_file.exists():
            side_file.replace(backup.with_name(backup.name + suffix))
    return backup


def build_database(
    target: Path,
    fill: Callable[[sqlite3.Connection], None],
    *,
    fts: bool,
    replace_at: str | None = None,
) -> Path | None:
    """Create a database next to ``target`` and move it into place only when complete.

    ``fill`` runs inside one write transaction. On any error the partial file is
    removed and ``target`` is left untouched. An existing ``target`` is a conflict
    unless ``replace_at`` (a timestamp) is given: then the old database is moved to a
    backup file, whose path is returned, after the new one is complete.
    """
    temporary = target.with_name(f"{target.name}.{os.getpid()}.tmp")
    temporary.unlink(missing_ok=True)
    backup: Path | None = None
    try:
        with closing(repository.connect(temporary, wal=False)) as connection:
            repository.migrate(connection, fts=fts)
            with repository.write_tx(connection):
                fill(connection)
            problems = connection.execute("PRAGMA integrity_check").fetchone()[0]
            if problems != "ok":
                raise ConflictError(f"new database failed its integrity check: {problems}")
        _restrict(temporary, 0o600)
        if replace_at is not None and target.exists():
            backup = set_aside_existing(target, replace_at)
        try:
            paths.move_into_place(temporary, target, overwrite=False)
        except FileExistsError:
            raise ConflictError(f"{target} was created by another process") from None
    finally:
        temporary.unlink(missing_ok=True)
    return backup


def init_project(
    home: Path,
    slug: str,
    name: str | None = None,
    description: str = "",
    *,
    force: bool = False,
    fts: bool | None = None,
    actor: str = "cli",
    clock: Callable[[], str] = utc_now,
    new_id: Callable[[], str] = lambda: str(uuid.uuid4()),
) -> tuple[Path, Path | None]:
    """Create the database for a new project.

    Returns the database path and, when ``force`` replaced an existing database,
    the path the old one was moved to.
    """
    db_file = paths.db_path(home, slug)
    project_name = clean_text(slug if name is None else name, "name", models.MAX_NAME, min_length=1)
    project_description = clean_text(
        description, "description", models.MAX_DESCRIPTION, multiline=True
    )
    actor = clean_text(actor, "actor", models.MAX_ACTOR, min_length=1)
    if db_file.exists() and not force:
        raise ConflictError(
            f"project {slug!r} already exists; use --force to start over (the old database is kept"
            " as a backup)"
        )
    now = clock()
    project = Project(new_id(), slug, project_name, project_description, now, now)

    db_file.parent.mkdir(parents=True, exist_ok=True)
    _restrict(db_file.parent, 0o700)

    def fill(connection: sqlite3.Connection) -> None:
        repository.insert_project(connection, project)
        repository.insert_event(connection, now, actor, "init", None, slug)

    backup = build_database(
        db_file, fill, fts=fts_wanted() if fts is None else fts, replace_at=now if force else None
    )
    return db_file, backup


def open_project(home: Path, slug: str) -> sqlite3.Connection:
    """Open an existing project and make sure its schema is usable."""
    db_file = paths.db_path(home, slug)
    if not db_file.is_file():
        raise NotFoundError(f"project {slug!r} does not exist; create it with: init {slug}")
    connection = repository.connect(db_file)
    try:
        repository.migrate(connection, fts=False)
        stored = repository.fetch_project(connection).slug
        if stored != slug:
            # A copy or hard link of another project's file: never mix two projects.
            raise StorageError(
                f"the database in project directory {slug!r} belongs to project {stored!r}"
            )
    except BaseException:
        connection.close()
        raise
    return connection


def list_projects(home: Path) -> list[str]:
    root = home / "projects"
    if not root.is_dir():
        return []
    slugs = []
    for child in root.iterdir():
        try:
            paths.validate_slug(child.name)
        except Exception:  # noqa: S112 - foreign directories are simply not projects
            continue
        if (child / paths.DB_NAME).is_file():
            slugs.append(child.name)
    return sorted(slugs)
