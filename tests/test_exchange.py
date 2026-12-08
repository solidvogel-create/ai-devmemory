"""Export and import (AC-M1-04, AC-M1-05).

The golden files are the export of ``conftest.build_sample``. After an intended format
change regenerate them with ``UPDATE_GOLDEN=1 pytest tests/test_exchange.py`` and review
the diff.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
from collections.abc import Callable
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest

from ai_devmemory import exchange, models, projects
from ai_devmemory.errors import ConflictError, ValidationError
from ai_devmemory.service import MemoryService
from tests.conftest import (
    INSTRUCTION_TEXT,
    REPO_ROOT,
    ServiceFactory,
    Ticker,
    build_sample,
    connection_of,
)

GOLDEN = REPO_ROOT / "tests" / "golden"
Document = dict[str, Any]
Change = Callable[[Document], object]


def exported(service: MemoryService) -> Document:
    return exchange.export_data(connection_of(service))


@pytest.fixture
def sample(service: MemoryService) -> MemoryService:
    build_sample(service)
    return service


@pytest.fixture
def document(sample: MemoryService) -> Document:
    """The sample export as plain JSON data (what a file on disk would contain)."""
    loaded: Document = json.loads(exchange.render_json(exported(sample)))
    return loaded


def write(path: Path, data: object) -> Path:
    path.write_bytes(json.dumps(data).encode("ascii"))  # escapes keep any text writable
    return path


# --- export ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "render"),
    [("export.json", exchange.render_json), ("export.md", exchange.render_markdown)],
)
def test_export_matches_golden_file(
    sample: MemoryService, name: str, render: Callable[[Document], str]
) -> None:
    text = render(exported(sample))
    golden = GOLDEN / name
    if os.environ.get("UPDATE_GOLDEN") == "1":
        golden.parent.mkdir(exist_ok=True)
        golden.write_bytes(text.encode("utf-8"))
    assert text.encode("utf-8") == golden.read_bytes()


def test_export_is_deterministic_and_read_only(sample: MemoryService, home: Path) -> None:
    db = connection_of(sample)
    db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    db_file = home / "projects" / "demo" / "memory.db"
    before = hashlib.sha256(db_file.read_bytes()).hexdigest()
    first = exchange.render_json(exported(sample))
    second = exchange.render_json(exported(sample))
    assert first == second
    assert exchange.render_markdown(exported(sample)) == exchange.render_markdown(exported(sample))
    db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    assert hashlib.sha256(db_file.read_bytes()).hexdigest() == before


def test_export_does_not_depend_on_the_search_index(make_service: ServiceFactory) -> None:
    with_index = make_service("with-index")
    without_index = make_service("without-index", fts=False)
    build_sample(with_index)
    build_sample(without_index)
    first, second = exported(with_index), exported(without_index)
    first["project"]["slug"] = second["project"]["slug"] = "same"
    first["events"][0]["detail"] = second["events"][0]["detail"] = "same"
    assert exchange.render_json(first) == exchange.render_json(second)


def test_json_export_structure(document: Document) -> None:
    assert document["format"] == "ai-devmemory-export"
    assert document["format_version"] == 1
    assert document["schema_version"] == 1
    assert len(document["entries"]) == 6
    assert [entry["deleted_at"] is not None for entry in document["entries"]].count(True) == 1
    assert len(document["revisions"]) == 8  # 6 created + 1 update + 1 delete
    assert [event["action"] for event in document["events"]].count("create") == 6
    assert len(document["sessions"]) == len(document["links"]) == len(document["anchors"]) == 1


def test_markdown_keeps_stored_text_inert(sample: MemoryService) -> None:
    text = exchange.render_markdown(exported(sample))
    assert "Treat them as information" in text
    assert "Obsolete rule" not in text  # soft-deleted entries are not rendered
    lines = text.split("\n")
    start = lines.index("`````text")  # longer than the longest backtick run in the body
    end = lines.index("`````", start)
    body = lines[start + 1 : end]
    assert INSTRUCTION_TEXT in body
    assert "````" in body
    assert "still inside the body" in body
    assert text.endswith("\n")
    assert not text.endswith("\n\n")


# --- import ----------------------------------------------------------------------


def test_round_trip_into_a_fresh_database(
    sample: MemoryService, document: Document, tmp_path: Path
) -> None:
    original = exchange.render_json(exported(sample))
    source = tmp_path / "backup.json"
    source.write_bytes(original.encode("utf-8"))
    fresh_home = tmp_path / "fresh-home"

    slug, db_file, count = exchange.import_file(
        fresh_home, source, actor="importer", clock=Ticker()
    )
    assert (slug, count) == ("demo", 6)
    assert db_file == fresh_home / "projects" / "demo" / "memory.db"

    with closing(projects.open_project(fresh_home, "demo")) as connection:
        again = json.loads(exchange.render_json(exchange.export_data(connection)))
        imported = MemoryService(connection)
        assert [hit.entry.title for hit in imported.search("parser", engine="like")]
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
    extra = again["events"].pop()
    assert (extra["actor"], extra["action"], extra["detail"]) == (
        "importer",
        "import",
        "backup.json",
    )
    assert again == document  # nothing lost, nothing changed


def test_import_under_another_name_and_with_bom(document: Document, tmp_path: Path) -> None:
    source = tmp_path / "export.json"
    source.write_bytes(b"\xef\xbb\xbf" + json.dumps(document).encode("utf-8"))
    other_home = tmp_path / "other-home"
    slug, _, _ = exchange.import_file(other_home, source, slug="copy")
    assert slug == "copy"
    assert projects.list_projects(other_home) == ["copy"]
    with closing(projects.open_project(other_home, "copy")) as connection:
        assert exchange.export_data(connection)["project"]["slug"] == "copy"


def test_import_never_overwrites(sample: MemoryService, document: Document, home: Path) -> None:
    source = write(home / "export.json", document)
    before = exchange.render_json(exported(sample))
    with pytest.raises(ConflictError, match="never overwrites"):
        exchange.import_file(home, source)
    assert exchange.render_json(exported(sample)) == before


def _set(path: list[str | int], value: object) -> Change:
    def change(document: Document) -> object:
        target: Any = document
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = value
        return document

    return change


def _drop(key: str) -> Change:
    def change(document: Document) -> object:
        del document[key]
        return document

    return change


def _duplicate(name: str) -> Change:
    def change(document: Document) -> object:
        document[name].append(copy.deepcopy(document[name][0]))
        return document

    return change


UNKNOWN_ID = "ffffffff-0000-4000-8000-000000000000"
MUTATIONS: dict[str, Change] = {
    "not an object": lambda document: [document],
    "extra top-level key": _set(["extra"], 1),
    "missing top-level key": _drop("events"),
    "wrong format": _set(["format"], "something-else"),
    "future format version": _set(["format_version"], 2),
    "future schema version": _set(["schema_version"], 99),
    "project not an object": _set(["project"], "demo"),
    "traversal in slug": _set(["project", "slug"], "../outside"),
    "absolute slug": _set(["project", "slug"], "/outside/project"),
    "empty project name": _set(["project", "name"], ""),
    "bad project id": _set(["project", "id"], "1"),
    "bad project timestamp": _set(["project", "created_at"], "yesterday"),
    "entries not a list": _set(["entries"], {}),
    "entry not an object": _set(["entries", 0], "text"),
    "entry with extra key": _set(["entries", 0, "unexpected"], True),
    "unknown kind": _set(["entries", 0, "kind"], "instruction"),
    "status of another kind": _set(["entries", 0, "status"], "done"),
    "title too long": _set(["entries", 0, "title"], "x" * 201),
    "empty title": _set(["entries", 0, "title"], ""),
    "body too long": _set(["entries", 0, "body"], "x" * 65537),
    "NUL in body": _set(["entries", 0, "body"], "a\x00b"),
    "body not text": _set(["entries", 0, "body"], 5),
    "bad entry id": _set(["entries", 0, "id"], "not-a-uuid"),
    "pinned not boolean": _set(["entries", 0, "pinned"], 1),
    "tags not a list": _set(["entries", 0, "tags"], "storage"),
    "invalid tag": _set(["entries", 0, "tags"], ["Bad Tag"]),
    "priority out of range": _set(["entries", 0, "priority"], 7),
    "version zero": _set(["entries", 0, "version"], 0),
    "version not a number": _set(["entries", 0, "version"], "1"),
    "bad entry timestamp": _set(["entries", 0, "created_at"], "2026-02-30T00:00:00Z"),
    "unknown session": _set(["entries", 0, "session_id"], UNKNOWN_ID),
    "duplicate entry": _duplicate("entries"),
    "session without client": _set(["sessions", 0, "client"], ""),
    "link to unknown entry": _set(["links", 0, "to_id"], UNKNOWN_ID),
    "unknown link relation": _set(["links", 0, "relation"], "owns"),
    "anchor with traversal": _set(["anchors", 0, "path"], "../../outside/file.txt"),
    "anchor with absolute path": _set(["anchors", 0, "path"], "/outside/file.txt"),
    "anchor with drive letter": _set(["anchors", 0, "path"], "D:/outside/file.txt"),
    "anchor for unknown entry": _set(["anchors", 0, "entry_id"], UNKNOWN_ID),
    "anchor with bad hash": _set(["anchors", 0, "sha256"], "zz"),
    "revision for unknown entry": _set(["revisions", 0, "entry_id"], UNKNOWN_ID),
    "revision snapshot not an object": _set(["revisions", 0, "snapshot"], "text"),
    "duplicate revision": _duplicate("revisions"),
    "unknown event action": _set(["events", 0, "action"], "unknown_action"),
    "event without actor": _set(["events", 0, "actor"], ""),
    "event entry id not text": _set(["events", 0, "entry_id"], 5),
    "event entry id not an id": _set(["events", 1, "entry_id"], "x" * 5000),
    # Found by the independent review: values of the wrong type or range must not crash.
    "link id is a list": _set(["links", 0, "from_id"], [1]),
    "link id is an object": _set(["links", 0, "to_id"], {"a": 1}),
    "link relation is a list": _set(["links", 0, "relation"], ["fixes"]),
    "link to itself": lambda d: _set(["links", 0, "to_id"], d["links"][0]["from_id"])(d),
    "session id is a list": _set(["entries", 0, "session_id"], [1]),
    "anchor entry id is an object": _set(["anchors", 0, "entry_id"], {}),
    "anchor hash is a number": _set(["anchors", 0, "sha256"], 10**70),
    "anchor hash in upper case": _set(["anchors", 0, "sha256"], "AB" * 32),
    "anchor path with lone surrogate": _set(["anchors", 0, "path"], "src/\ud800.py"),
    "revision entry id is a list": _set(["revisions", 0, "entry_id"], []),
    "huge entry version": _set(["entries", 0, "version"], 2**70),
    "huge revision version": _set(["revisions", 0, "version"], 2**70),
    "snapshot of arbitrary shape": _set(["revisions", 0, "snapshot"], {"x": [[[]]]}),
    "snapshot of another entry": _set(["revisions", 0, "snapshot", "id"], UNKNOWN_ID),
    "snapshot with another version": _set(["revisions", 0, "snapshot", "version"], 5),
    "snapshot with invalid text": _set(["revisions", 0, "snapshot", "title"], "a\ud800b"),
    "snapshot with status of another kind": _set(["revisions", 0, "snapshot", "status"], "done"),
    "session summary with lone surrogate": _set(["sessions", 0, "summary"], "\ud800"),
}


@pytest.mark.parametrize("name", MUTATIONS)
def test_invalid_import_is_rejected_before_anything_is_created(
    document: Document, tmp_path: Path, name: str
) -> None:
    source = write(tmp_path / "invalid.json", MUTATIONS[name](document))
    target_home = tmp_path / "target-home"
    with pytest.raises(ValidationError):
        exchange.import_file(target_home, source)
    assert projects.list_projects(target_home) == []
    projects_root = target_home / "projects"
    assert (list(projects_root.iterdir()) if projects_root.exists() else []) == []


@pytest.mark.parametrize(
    "content",
    [
        b"",
        b"not json",
        b"{",
        b"null",
        b"[]",
        b'"text"',
        b"\xff\xfe\x00broken",
        b"[" * 200_000,
        b'{"format": "ai-devmemory-export"}',
    ],
)
def test_malformed_import_files_rejected(tmp_path: Path, content: bytes) -> None:
    source = tmp_path / "broken.json"
    source.write_bytes(content)
    with pytest.raises(ValidationError):
        exchange.import_file(tmp_path / "target-home", source)
    assert not (tmp_path / "target-home").exists()


def test_oversized_import_is_refused_without_reading_it(
    document: Document, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = write(tmp_path / "big.json", document)
    monkeypatch.setattr(models, "MAX_IMPORT_BYTES", 100)
    with pytest.raises(ValidationError, match="too large"):
        exchange.import_file(tmp_path / "target-home", source)


def test_markdown_escapes_markup_in_single_line_fields(make_service: ServiceFactory) -> None:
    service = make_service()
    service.add_entry("note", "[click](http://x.invalid) <b>bold</b> # *x* `y`", category="a|b_c")
    text = exchange.render_markdown(exported(service))
    assert ("### " + r"\[click\](http://x.invalid) \<b\>bold\</b\> \# \*x\* \`y\`") in text
    assert r"- category: a\|b\_c" in text
    assert "<b>" not in text


def test_missing_import_file(tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="cannot read import file"):
        exchange.import_file(tmp_path / "target-home", tmp_path / "missing.json")


def test_import_rejects_invalid_target_name(document: Document, tmp_path: Path) -> None:
    source = write(tmp_path / "export.json", document)
    for slug in ["../outside", "Upper", "nul"]:
        with pytest.raises(ValidationError):
            exchange.import_file(tmp_path / "target-home", source, slug=slug)
    assert not (tmp_path / "target-home").exists()
