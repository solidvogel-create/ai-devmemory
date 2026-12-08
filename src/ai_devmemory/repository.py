"""SQLite access: connections, transactions, migrations and row-level statements.

Rule SR-01: user data only ever travels as bound parameters. The few statements that
are assembled at runtime interpolate nothing but ``?`` placeholders and column names
from module constants; those lines carry an explicit ``noqa: S608`` with this reason.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

from ai_devmemory.errors import ConflictError, StorageError
from ai_devmemory.models import Entry, Project
from ai_devmemory.schema import FTS_SCHEMA, MIGRATIONS, SCHEMA_VERSION, load_schema

BUSY_TIMEOUT_MS = 5000

ENTRY_COLUMNS: tuple[str, ...] = (
    "id",
    "kind",
    "title",
    "body",
    "status",
    "priority",
    "pinned",
    "category",
    "session_id",
    "author",
    "created_at",
    "updated_at",
    "verified_at",
    "review_after",
    "deleted_at",
    "version",
)
_ENTRY_SELECT = ", ".join(f"e.{column}" for column in ENTRY_COLUMNS)
_INSERT_ENTRY = (
    f"INSERT INTO entry ({', '.join(ENTRY_COLUMNS)}) "  # noqa: S608 - constants only
    f"VALUES ({', '.join('?' * len(ENTRY_COLUMNS))})"
)
_IN_CHUNK = 500


def canonical_json(value: object) -> str:
    """Deterministic JSON used for revision snapshots."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _placeholders(count: int) -> str:
    return ", ".join("?" * count)


def connect(path: Path | str, *, wal: bool = True) -> sqlite3.Connection:
    """Open a database in autocommit mode; writes use :func:`write_tx`."""
    connection = sqlite3.connect(str(path), timeout=BUSY_TIMEOUT_MS / 1000, isolation_level=None)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
        if wal and str(path) != ":memory:":
            connection.execute("PRAGMA journal_mode = WAL")
    except BaseException:
        connection.close()  # an unreadable file must not stay locked (matters on Windows)
        raise
    return connection


@contextmanager
def write_tx(connection: sqlite3.Connection) -> Iterator[None]:
    """Run a write transaction that takes the write lock up front.

    ``BEGIN IMMEDIATE`` makes concurrent writers queue on the busy timeout instead of
    failing halfway through. Any exception rolls everything back.
    """
    connection.execute("BEGIN IMMEDIATE")
    try:
        yield
    except BaseException:
        connection.execute("ROLLBACK")
        raise
    else:
        connection.execute("COMMIT")


@contextmanager
def read_tx(connection: sqlite3.Connection) -> Iterator[None]:
    """Run reads that belong together against one state of the database.

    Without it every statement sees the newest commit, so a concurrent writer could
    slip in between, for example, reading an entry and reading its tags. Joins a
    transaction that is already open.
    """
    if connection.in_transaction:
        yield
        return
    connection.execute("BEGIN")
    try:
        yield
    finally:
        connection.execute("ROLLBACK")  # nothing was written; this only ends the snapshot


def table_exists(connection: sqlite3.Connection, name: str) -> bool:
    row = connection.execute("SELECT 1 FROM sqlite_master WHERE name = ?", (name,)).fetchone()
    return row is not None


def has_fts(connection: sqlite3.Connection) -> bool:
    return table_exists(connection, "entry_fts")


def schema_version(connection: sqlite3.Connection) -> int:
    """Version stored in the database; 0 for an empty database."""
    if not table_exists(connection, "meta"):
        return 0
    row = connection.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
    try:
        return int(row[0])
    except (TypeError, ValueError):
        raise StorageError("database has no readable schema version") from None


def migrate(connection: sqlite3.Connection, *, fts: bool) -> None:
    """Bring the database to the current schema version.

    Refuses databases written by a newer version of the tool. When ``fts`` is true
    and the index is missing, it is created and rebuilt from the entry table.
    """
    current = schema_version(connection)
    if current > SCHEMA_VERSION:
        raise StorageError(
            f"database schema version {current} is newer than this tool supports "
            f"({SCHEMA_VERSION}); upgrade ai-devmemory"
        )
    for version, filename in MIGRATIONS:
        if version > current:
            connection.executescript(load_schema(filename))
            connection.execute(
                "UPDATE meta SET value = ? WHERE key = 'schema_version'", (str(version),)
            )
    if fts and not has_fts(connection):
        connection.executescript(load_schema(FTS_SCHEMA))


# --- project -----------------------------------------------------------------


def insert_project(connection: sqlite3.Connection, project: Project) -> None:
    connection.execute(
        "INSERT INTO project (id, slug, name, description, created_at, updated_at)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (
            project.id,
            project.slug,
            project.name,
            project.description,
            project.created_at,
            project.updated_at,
        ),
    )


def fetch_project(connection: sqlite3.Connection) -> Project:
    row = connection.execute(
        "SELECT id, slug, name, description, created_at, updated_at FROM project"
    ).fetchone()
    if row is None:
        raise StorageError("database contains no project record")
    return Project(*row)


# --- entries -----------------------------------------------------------------


def _entry_values(entry: Entry) -> tuple[object, ...]:
    return (
        entry.id,
        entry.kind,
        entry.title,
        entry.body,
        entry.status,
        entry.priority,
        int(entry.pinned),
        entry.category,
        entry.session_id,
        entry.author,
        entry.created_at,
        entry.updated_at,
        entry.verified_at,
        entry.review_after,
        entry.deleted_at,
        entry.version,
    )


def entry_from_row(row: sqlite3.Row, tags: Sequence[str]) -> Entry:
    return Entry(
        id=row["id"],
        kind=row["kind"],
        title=row["title"],
        body=row["body"],
        status=row["status"],
        priority=row["priority"],
        pinned=bool(row["pinned"]),
        category=row["category"],
        session_id=row["session_id"],
        author=row["author"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        verified_at=row["verified_at"],
        review_after=row["review_after"],
        deleted_at=row["deleted_at"],
        version=row["version"],
        tags=tuple(tags),
    )


def insert_entry(connection: sqlite3.Connection, entry: Entry) -> None:
    connection.execute(_INSERT_ENTRY, _entry_values(entry))
    set_tags(connection, entry.id, entry.tags)


def update_entry(connection: sqlite3.Connection, entry: Entry, expected_version: int) -> None:
    """Write the mutable columns; fails if the stored version is not the expected one."""
    cursor = connection.execute(
        "UPDATE entry SET title = ?, body = ?, status = ?, priority = ?, pinned = ?,"
        " category = ?, updated_at = ?, verified_at = ?, review_after = ?, deleted_at = ?,"
        " version = ? WHERE id = ? AND version = ?",
        (
            entry.title,
            entry.body,
            entry.status,
            entry.priority,
            int(entry.pinned),
            entry.category,
            entry.updated_at,
            entry.verified_at,
            entry.review_after,
            entry.deleted_at,
            entry.version,
            entry.id,
            expected_version,
        ),
    )
    if cursor.rowcount != 1:
        raise ConflictError(f"entry {entry.id} was changed concurrently")
    set_tags(connection, entry.id, entry.tags)


def set_tags(connection: sqlite3.Connection, entry_id: str, tags: Sequence[str]) -> None:
    connection.execute("DELETE FROM entry_tag WHERE entry_id = ?", (entry_id,))
    connection.executemany(
        "INSERT INTO entry_tag (entry_id, tag) VALUES (?, ?)", [(entry_id, tag) for tag in tags]
    )


def tags_for(connection: sqlite3.Connection, entry_ids: Sequence[str]) -> dict[str, list[str]]:
    """Tags of the given entries, each list sorted."""
    result: dict[str, list[str]] = {entry_id: [] for entry_id in entry_ids}
    for start in range(0, len(entry_ids), _IN_CHUNK):
        chunk = entry_ids[start : start + _IN_CHUNK]
        rows = connection.execute(
            "SELECT entry_id, tag FROM entry_tag"  # noqa: S608 - placeholders only
            f" WHERE entry_id IN ({_placeholders(len(chunk))}) ORDER BY tag",
            tuple(chunk),
        )
        for entry_id, tag in rows:
            result[entry_id].append(tag)
    return result


def _with_tags(connection: sqlite3.Connection, rows: Sequence[sqlite3.Row]) -> list[Entry]:
    tags = tags_for(connection, [row["id"] for row in rows])
    return [entry_from_row(row, tags[row["id"]]) for row in rows]


def find_entries_by_id(
    connection: sqlite3.Connection, id_or_prefix: str, *, exact: bool
) -> list[Entry]:
    """Entries whose id equals or starts with the given (already validated) text."""
    if exact:
        rows = connection.execute(
            f"SELECT {_ENTRY_SELECT} FROM entry e WHERE e.id = ?",  # noqa: S608 - constants only
            (id_or_prefix,),
        ).fetchall()
    else:
        # The prefix consists of [0-9a-f-] only (validated), so it holds no LIKE wildcards.
        rows = connection.execute(
            f"SELECT {_ENTRY_SELECT} FROM entry e"  # noqa: S608 - constants only
            " WHERE e.id LIKE ? ORDER BY e.seq LIMIT 3",
            (id_or_prefix + "%",),
        ).fetchall()
    return _with_tags(connection, rows)


def query_entries(
    connection: sqlite3.Connection,
    *,
    kinds: Sequence[str] = (),
    statuses: Sequence[str] = (),
    tags: Sequence[str] = (),
    include_deleted: bool = False,
    limit: int | None = None,
) -> list[Entry]:
    """Entries matching all given filters, newest change first."""
    where, params = _filters(kinds, statuses, tags, include_deleted)
    sql = (
        f"SELECT {_ENTRY_SELECT} FROM entry e"  # noqa: S608 - constants and placeholders only
        f" WHERE {where} ORDER BY e.updated_at DESC, e.seq DESC"
    )
    if limit is not None:
        sql += " LIMIT ?"
        params.append(limit)
    return _with_tags(connection, connection.execute(sql, params).fetchall())


def _filters(
    kinds: Sequence[str], statuses: Sequence[str], tags: Sequence[str], include_deleted: bool
) -> tuple[str, list[object]]:
    clauses = ["1 = 1"]
    params: list[object] = []
    if not include_deleted:
        clauses.append("e.deleted_at IS NULL")
    if kinds:
        clauses.append(f"e.kind IN ({_placeholders(len(kinds))})")
        params.extend(kinds)
    if statuses:
        clauses.append(f"e.status IN ({_placeholders(len(statuses))})")
        params.extend(statuses)
    for tag in tags:
        clauses.append("e.id IN (SELECT entry_id FROM entry_tag WHERE tag = ?)")
        params.append(tag)
    return " AND ".join(clauses), params


def search_fts(
    connection: sqlite3.Connection, match: str, kinds: Sequence[str], limit: int
) -> list[tuple[Entry, float]]:
    """Full-text search ranked by bm25 (lower is better)."""
    where, params = _filters(kinds, (), (), False)
    rows = connection.execute(
        f"SELECT {_ENTRY_SELECT}, bm25(entry_fts) AS rank"  # noqa: S608 - constants only
        " FROM entry_fts JOIN entry e ON e.seq = entry_fts.rowid"
        f" WHERE entry_fts MATCH ? AND {where} ORDER BY rank, e.seq LIMIT ?",
        [match, *params, limit],
    ).fetchall()
    entries = _with_tags(connection, rows)
    return [(entry, float(row["rank"])) for entry, row in zip(entries, rows, strict=True)]


def like_escape(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def search_like(
    connection: sqlite3.Connection, terms: Sequence[str], kinds: Sequence[str], limit: int
) -> list[Entry]:
    """Fallback search: every term must occur in the title or the body."""
    where, params = _filters(kinds, (), (), False)
    clauses = []
    term_params: list[object] = []
    for term in terms:
        clauses.append("(e.title LIKE ? ESCAPE '\\' OR e.body LIKE ? ESCAPE '\\')")
        pattern = f"%{like_escape(term)}%"
        term_params.extend([pattern, pattern])
    rows = connection.execute(
        f"SELECT {_ENTRY_SELECT} FROM entry e"  # noqa: S608 - constants and placeholders only
        f" WHERE {' AND '.join(clauses)} AND {where}"
        " ORDER BY e.updated_at DESC, e.seq DESC LIMIT ?",
        [*term_params, *params, limit],
    ).fetchall()
    return _with_tags(connection, rows)


# --- history and audit ---------------------------------------------------------


def insert_revision(
    connection: sqlite3.Connection, entry: Entry, changed_by: str, change_note: str
) -> None:
    connection.execute(
        "INSERT INTO entry_revision (entry_id, version, snapshot, changed_at, changed_by,"
        " change_note) VALUES (?, ?, ?, ?, ?, ?)",
        (
            entry.id,
            entry.version,
            canonical_json(entry.to_dict()),
            entry.updated_at,
            changed_by,
            change_note,
        ),
    )


def fetch_revisions(connection: sqlite3.Connection, entry_id: str) -> list[sqlite3.Row]:
    return connection.execute(
        "SELECT entry_id, version, snapshot, changed_at, changed_by, change_note"
        " FROM entry_revision WHERE entry_id = ? ORDER BY version",
        (entry_id,),
    ).fetchall()


def insert_event(
    connection: sqlite3.Connection,
    at: str,
    actor: str,
    action: str,
    entry_id: str | None = None,
    detail: str = "",
) -> None:
    connection.execute(
        "INSERT INTO event_log (at, actor, action, entry_id, detail) VALUES (?, ?, ?, ?, ?)",
        (at, actor, action, entry_id, detail),
    )


def last_event_time(connection: sqlite3.Connection) -> str | None:
    row = connection.execute("SELECT at FROM event_log ORDER BY seq DESC LIMIT 1").fetchone()
    return None if row is None else str(row[0])
