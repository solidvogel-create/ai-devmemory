"""Domain vocabulary, limits and immutable records."""

from __future__ import annotations

from dataclasses import dataclass

KINDS: tuple[str, ...] = (
    "requirement",
    "decision",
    "task",
    "bug",
    "rule",
    "dependency",
    "status",
    "handoff",
    "note",
)

# Allowed statuses per kind. The first status is the default for new entries.
STATUSES_BY_KIND: dict[str, tuple[str, ...]] = {
    "task": ("open", "in_progress", "blocked", "done", "wontfix", "archived"),
    "bug": ("open", "in_progress", "done", "wontfix", "archived"),
    "decision": ("proposed", "accepted", "superseded", "deprecated", "archived"),
    "requirement": ("active", "deprecated", "superseded", "archived"),
    "rule": ("active", "deprecated", "superseded", "archived"),
    "dependency": ("active", "deprecated", "superseded", "archived"),
    "status": ("active", "archived"),
    "handoff": ("active", "archived"),
    "note": ("active", "archived"),
}

EVENT_ACTIONS: tuple[str, ...] = ("init", "create", "update", "delete", "restore", "import")
RELATIONS: tuple[str, ...] = (
    "relates_to",
    "supersedes",
    "blocks",
    "fixes",
    "implements",
    "depends_on",
)
MAX_VERSION = 2**31 - 1

MAX_TITLE = 200
MAX_BODY = 65536
MAX_NAME = 200
MAX_DESCRIPTION = 65536
MAX_TAG = 50
MAX_TAGS_PER_ENTRY = 32
MAX_CATEGORY = 50
MAX_ACTOR = 100
MAX_NOTE = 1000
MAX_QUERY = 500
MAX_QUERY_TERMS = 32
MAX_IMPORT_BYTES = 50 * 1024 * 1024
MIN_ID_PREFIX = 8

EXPORT_FORMAT = "ai-devmemory-export"
EXPORT_FORMAT_VERSION = 1


@dataclass(frozen=True)
class Project:
    id: str
    slug: str
    name: str
    description: str
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class Entry:
    id: str
    kind: str
    title: str
    body: str
    status: str
    priority: int
    pinned: bool
    category: str
    session_id: str | None
    author: str
    created_at: str
    updated_at: str
    verified_at: str | None
    review_after: str | None
    deleted_at: str | None
    version: int
    tags: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        """Plain, JSON-serialisable representation with a stable key set."""
        return {
            "id": self.id,
            "kind": self.kind,
            "title": self.title,
            "body": self.body,
            "status": self.status,
            "priority": self.priority,
            "pinned": self.pinned,
            "category": self.category,
            "session_id": self.session_id,
            "author": self.author,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "verified_at": self.verified_at,
            "review_after": self.review_after,
            "deleted_at": self.deleted_at,
            "version": self.version,
            "tags": list(self.tags),
        }


@dataclass(frozen=True)
class SearchHit:
    entry: Entry
    rank: float
    engine: str  # "fts" or "like"


@dataclass(frozen=True)
class Check:
    """One line of the doctor report."""

    name: str
    ok: bool
    detail: str
