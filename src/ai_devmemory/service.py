"""Use cases on one project database.

Every write validates its input, runs in a single transaction, stores a full revision
snapshot and appends an audit event. A write either commits completely or raises;
nothing is queued or dropped silently (ADR-0007).
"""

from __future__ import annotations

import dataclasses
import sqlite3
import uuid
from collections.abc import Callable, Iterable, Sequence

from ai_devmemory import models, repository
from ai_devmemory import validation as v
from ai_devmemory.errors import ConflictError, NotFoundError, ValidationError
from ai_devmemory.models import Entry, Project, SearchHit

SEARCH_ENGINES = ("auto", "fts", "like")
MAX_LIMIT = 1000


def _validate_limit(limit: object) -> int:
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= MAX_LIMIT:
        raise ValidationError(f"limit must be between 1 and {MAX_LIMIT}")
    return limit


class MemoryService:
    """Operations on the project stored in ``connection``."""

    def __init__(
        self,
        connection: sqlite3.Connection,
        *,
        actor: str = "cli",
        clock: Callable[[], str] = v.utc_now,
        new_id: Callable[[], str] = lambda: str(uuid.uuid4()),
    ) -> None:
        self._db = connection
        self._actor = v.clean_text(actor, "actor", models.MAX_ACTOR, min_length=1)
        self._clock = clock
        self._new_id = new_id

    # --- reading -----------------------------------------------------------------

    def project(self) -> Project:
        return repository.fetch_project(self._db)

    def get_entry(self, id_or_prefix: str, *, include_deleted: bool = False) -> Entry:
        """Find one entry by its UUID or by a unique prefix of it."""
        exact = isinstance(id_or_prefix, str) and v.is_full_id(id_or_prefix)
        if not exact:
            v.validate_id_prefix(id_or_prefix)
        with repository.read_tx(self._db):
            matches = repository.find_entries_by_id(self._db, id_or_prefix, exact=exact)
        if not include_deleted:
            matches = [entry for entry in matches if entry.deleted_at is None]
        if not matches:
            raise NotFoundError(f"no entry with id {id_or_prefix!r}")
        if len(matches) > 1:
            raise ConflictError(f"id prefix {id_or_prefix!r} is ambiguous; use more characters")
        return matches[0]

    def list_entries(
        self,
        *,
        kinds: Iterable[str] = (),
        statuses: Iterable[str] = (),
        tags: Iterable[str] = (),
        include_deleted: bool = False,
        limit: int | None = None,
    ) -> list[Entry]:
        kind_list = [v.validate_kind(kind) for kind in kinds]
        status_list = list(statuses)
        known = {status for allowed in models.STATUSES_BY_KIND.values() for status in allowed}
        for status in status_list:
            if status not in known:
                raise ValidationError(f"unknown status {status!r}")
        with repository.read_tx(self._db):
            return repository.query_entries(
                self._db,
                kinds=kind_list,
                statuses=status_list,
                tags=v.validate_tags(tags),
                include_deleted=include_deleted,
                limit=None if limit is None else _validate_limit(limit),
            )

    def history(self, id_or_prefix: str) -> list[sqlite3.Row]:
        with repository.read_tx(self._db):
            entry = self.get_entry(id_or_prefix, include_deleted=True)
            return repository.fetch_revisions(self._db, entry.id)

    def search(
        self,
        query: str,
        *,
        kinds: Iterable[str] = (),
        limit: int = 20,
        engine: str = "auto",
    ) -> list[SearchHit]:
        """Search titles and bodies of non-deleted entries.

        The query is split on whitespace and every term must match. Terms are always
        treated as literal text: with FTS5 each term becomes a quoted phrase, with the
        LIKE fallback wildcards are escaped. No query syntax is ever interpreted.
        """
        text = v.clean_text(query, "query", models.MAX_QUERY, min_length=1)
        terms = text.split()
        if not terms:
            raise ValidationError("query must not be empty")
        if len(terms) > models.MAX_QUERY_TERMS:
            raise ValidationError(f"query has too many terms (max {models.MAX_QUERY_TERMS})")
        if engine not in SEARCH_ENGINES:
            raise ValidationError(f"engine must be one of: {', '.join(SEARCH_ENGINES)}")
        kind_list = [v.validate_kind(kind) for kind in kinds]
        limit = _validate_limit(limit)

        with repository.read_tx(self._db):
            fts_available = repository.has_fts(self._db)
            if engine == "fts" and not fts_available:
                raise ValidationError("this project has no full-text index; use --engine like")
            if engine == "like" or not fts_available:
                entries = repository.search_like(self._db, terms, kind_list, limit)
                return [SearchHit(entry, 0.0, "like") for entry in entries]

            match = " ".join('"' + term.replace('"', '""') + '"' for term in terms)
            try:
                ranked = repository.search_fts(self._db, match, kind_list, limit)
            except sqlite3.OperationalError as error:
                if "fts5" not in str(error).lower():
                    raise
                raise ValidationError("query cannot be used for full-text search") from None
            return [SearchHit(entry, rank, "fts") for entry, rank in ranked]

    # --- writing -----------------------------------------------------------------

    def add_entry(
        self,
        kind: str,
        title: str,
        body: str = "",
        *,
        status: str | None = None,
        priority: int = 2,
        pinned: bool = False,
        category: str = "",
        tags: Iterable[str] = (),
        review_after: str | None = None,
    ) -> Entry:
        kind = v.validate_kind(kind)
        now = self._clock()
        entry = Entry(
            id=v.validate_id(self._new_id()),
            kind=kind,
            title=v.clean_text(title, "title", models.MAX_TITLE, min_length=1),
            body=v.clean_text(body, "body", models.MAX_BODY, multiline=True),
            status=v.default_status(kind) if status is None else v.validate_status(kind, status),
            priority=v.validate_priority(priority),
            pinned=bool(pinned),
            category=v.clean_text(category, "category", models.MAX_CATEGORY),
            session_id=None,
            author=self._actor,
            created_at=now,
            updated_at=now,
            verified_at=None,
            review_after=v.validate_optional_timestamp(review_after, "review_after"),
            deleted_at=None,
            version=1,
            tags=v.validate_tags(tags),
        )
        with repository.write_tx(self._db):
            repository.insert_entry(self._db, entry)
            repository.insert_revision(self._db, entry, self._actor, "created")
            repository.insert_event(self._db, now, self._actor, "create", entry.id, kind)
        return entry

    def update_entry(
        self,
        id_or_prefix: str,
        *,
        title: str | None = None,
        body: str | None = None,
        status: str | None = None,
        priority: int | None = None,
        pinned: bool | None = None,
        category: str | None = None,
        tags: Iterable[str] | None = None,
        add_tags: Iterable[str] = (),
        remove_tags: Iterable[str] = (),
        review_after: str | None = None,
        clear_review_after: bool = False,
        verified: bool = False,
        expect_version: int | None = None,
        note: str = "",
    ) -> Entry:
        """Change the given fields. Raises if nothing would change."""
        note = v.clean_text(note, "note", models.MAX_NOTE)
        with repository.write_tx(self._db):
            current = self.get_entry(id_or_prefix)
            self._check_version(current, expect_version)
            now = self._clock()

            new_tags = set(current.tags if tags is None else v.validate_tags(tags))
            new_tags |= set(v.validate_tags(add_tags))
            new_tags -= set(v.validate_tags(remove_tags))
            changes: dict[str, object] = {
                "title": current.title
                if title is None
                else v.clean_text(title, "title", models.MAX_TITLE, min_length=1),
                "body": current.body
                if body is None
                else v.clean_text(body, "body", models.MAX_BODY, multiline=True),
                "status": current.status
                if status is None
                else v.validate_status(current.kind, status),
                "priority": current.priority if priority is None else v.validate_priority(priority),
                "pinned": current.pinned if pinned is None else bool(pinned),
                "category": current.category
                if category is None
                else v.clean_text(category, "category", models.MAX_CATEGORY),
                "tags": v.validate_tags(new_tags),
                "review_after": None
                if clear_review_after
                else current.review_after
                if review_after is None
                else v.validate_timestamp(review_after, "review_after"),
                "verified_at": now if verified else current.verified_at,
            }
            changed = sorted(
                name for name, value in changes.items() if getattr(current, name) != value
            )
            if not changed:
                raise ValidationError("nothing to update: the entry already has these values")
            updated = dataclasses.replace(
                current,
                updated_at=now,
                version=current.version + 1,
                **changes,  # type: ignore[arg-type]
            )
            repository.update_entry(self._db, updated, current.version)
            repository.insert_revision(self._db, updated, self._actor, note)
            repository.insert_event(
                self._db, now, self._actor, "update", updated.id, ", ".join(changed)
            )
        return updated

    def delete_entry(self, id_or_prefix: str, *, expect_version: int | None = None) -> Entry:
        """Soft delete: the entry disappears from lists and search, its history stays."""
        return self._set_deleted(id_or_prefix, True, expect_version)

    def restore_entry(self, id_or_prefix: str, *, expect_version: int | None = None) -> Entry:
        return self._set_deleted(id_or_prefix, False, expect_version)

    def _set_deleted(self, id_or_prefix: str, deleted: bool, expect_version: int | None) -> Entry:
        with repository.write_tx(self._db):
            current = self.get_entry(id_or_prefix, include_deleted=True)
            self._check_version(current, expect_version)
            if (current.deleted_at is not None) == deleted:
                state = "already deleted" if deleted else "not deleted"
                raise ConflictError(f"entry {current.id} is {state}")
            now = self._clock()
            action = "delete" if deleted else "restore"
            updated = dataclasses.replace(
                current,
                deleted_at=now if deleted else None,
                updated_at=now,
                version=current.version + 1,
            )
            repository.update_entry(self._db, updated, current.version)
            repository.insert_revision(self._db, updated, self._actor, action + "d")
            repository.insert_event(self._db, now, self._actor, action, updated.id)
        return updated

    @staticmethod
    def _check_version(entry: Entry, expect_version: int | None) -> None:
        if expect_version is not None and entry.version != expect_version:
            raise ConflictError(
                f"entry {entry.id} is at version {entry.version}, expected {expect_version}"
            )


def entry_warnings(entry: Entry) -> list[str]:
    """Human-readable warnings about content that probably should not be stored."""
    return [
        f"the entry looks like it contains a {label}; do not store secrets in project memory"
        for label in v.secret_warnings(entry.title, entry.body)
    ]


def unique_strings(values: Sequence[str] | None) -> list[str]:
    """Helper for the CLI: drop duplicates but keep the order."""
    return list(dict.fromkeys(values or ()))
