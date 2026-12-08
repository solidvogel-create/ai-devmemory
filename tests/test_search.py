"""Search with FTS5 and with the LIKE fallback (AC-M1-03, AC-M1-05)."""

from __future__ import annotations

import sqlite3

import pytest

from ai_devmemory import projects, repository
from ai_devmemory.errors import ValidationError
from ai_devmemory.service import MemoryService
from tests.conftest import ServiceFactory, connection_of

needs_fts = pytest.mark.skipif(not projects.fts_wanted(), reason="SQLite build without FTS5")

CORPUS = [
    ("decision", "Use SQLite for storage", "One database file per project, no server."),
    ("task", "Write parser tests", "Cover unicode input and empty files."),
    ("bug", "Parser crashes on empty input", "Traceback in tokenizer when the file is empty."),
    ("note", "Meeting summary", "We discussed storage, backups and the parser roadmap."),
    ("rule", "Never store credentials", "Tokens and passwords do not belong in project memory."),
]
SIMPLE_QUERIES = [
    "parser",
    "storage",
    "empty",
    "PARSER",
    "parser empty",
    "empty parser",
    "storage database",
    "credentials",
    "unicode",
    "nothing-matches-this",
    "parser storage",
]


def fill(service: MemoryService) -> dict[str, str]:
    return {title: service.add_entry(kind, title, body).id for kind, title, body in CORPUS}


def found(service: MemoryService, query: str, **options: object) -> set[str]:
    return {hit.entry.title for hit in service.search(query, **options)}  # type: ignore[arg-type]


@needs_fts
def test_fts_ranks_by_bm25(service: MemoryService) -> None:
    fill(service)
    hits = service.search("parser")
    assert {hit.engine for hit in hits} == {"fts"}
    assert {hit.entry.title for hit in hits} == {
        "Write parser tests",
        "Parser crashes on empty input",
        "Meeting summary",
    }
    ranks = [hit.rank for hit in hits]
    assert ranks == sorted(ranks)  # bm25: lower is better, best hit first
    assert all(rank < 0 for rank in ranks)


@needs_fts
@pytest.mark.parametrize("query", SIMPLE_QUERIES)
def test_both_engines_find_the_same_entries(service: MemoryService, query: str) -> None:
    fill(service)
    assert found(service, query, engine="fts") == found(service, query, engine="like")


@needs_fts
def test_like_also_finds_substrings_fts_finds_words(service: MemoryService) -> None:
    """Documented difference: FTS5 matches whole words, the fallback matches substrings."""
    fill(service)
    assert found(service, "pars", engine="fts") == set()
    assert found(service, "pars", engine="like") == {
        "Write parser tests",
        "Parser crashes on empty input",
        "Meeting summary",
    }


def test_fallback_is_used_when_there_is_no_index(make_service: ServiceFactory) -> None:
    service = make_service(fts=False)
    fill(service)
    hits = service.search("parser empty")
    assert {hit.engine for hit in hits} == {"like"}
    assert {hit.entry.title for hit in hits} == {
        "Parser crashes on empty input",
        "Write parser tests",
    }
    with pytest.raises(ValidationError, match="no full-text index"):
        service.search("parser", engine="fts")


@pytest.mark.parametrize("fts", [True, False])
def test_filters_limit_and_deleted_entries(make_service: ServiceFactory, fts: bool) -> None:
    if fts and not projects.fts_wanted():
        pytest.skip("SQLite build without FTS5")
    service = make_service(fts=fts)
    ids = fill(service)
    assert found(service, "parser", kinds=["bug"]) == {"Parser crashes on empty input"}
    assert found(service, "parser", kinds=["bug", "task"]) == {
        "Parser crashes on empty input",
        "Write parser tests",
    }
    assert len(service.search("parser", limit=1)) == 1

    service.delete_entry(ids["Write parser tests"])
    assert "Write parser tests" not in found(service, "parser")
    service.restore_entry(ids["Write parser tests"])
    assert "Write parser tests" in found(service, "parser")


@pytest.mark.parametrize("fts", [True, False])
def test_index_follows_updates(make_service: ServiceFactory, fts: bool) -> None:
    if fts and not projects.fts_wanted():
        pytest.skip("SQLite build without FTS5")
    service = make_service(fts=fts)
    entry = service.add_entry("note", "Animal", "A synthetic zebra")
    assert found(service, "zebra") == {"Animal"}
    service.update_entry(entry.id, body="A synthetic giraffe")
    assert found(service, "zebra") == set()
    assert found(service, "giraffe") == {"Animal"}


HOSTILE_QUERIES = [
    '"',
    '""',
    '"unterminated',
    "*",
    "pars*",
    "NEAR(parser storage)",
    "parser OR storage",
    "parser AND",
    "NOT parser",
    "title:parser",
    "body : storage",
    "-parser",
    "^parser",
    "(parser",
    "parser)",
    "{title body}:parser",
    "a + b",
    "'; DROP TABLE entry; --",
    "%",
    "_",
    "100%",
    "\\",
    "\\%",
    "ünïcödé",
    "🚀",
    "x" * 500,
]


@pytest.mark.parametrize("fts", [True, False])
@pytest.mark.parametrize("query", HOSTILE_QUERIES)
def test_query_syntax_is_never_interpreted(
    make_service: ServiceFactory, fts: bool, query: str
) -> None:
    """Hostile queries return a list or a ValidationError; they never raise anything else
    and never change the database."""
    if fts and not projects.fts_wanted():
        pytest.skip("SQLite build without FTS5")
    service = make_service(fts=fts)
    fill(service)
    try:
        hits = service.search(query)
    except ValidationError:
        hits = []
    titles = {hit.entry.title for hit in hits}
    # None of the operator-looking queries may behave like an operator.
    assert "Use SQLite for storage" not in titles or "storage" in query.lower()
    db = connection_of(service)
    assert db.execute("SELECT count(*) FROM entry").fetchone()[0] == len(CORPUS)


@pytest.mark.parametrize("fts", [True, False])
def test_operators_are_plain_words(make_service: ServiceFactory, fts: bool) -> None:
    if fts and not projects.fts_wanted():
        pytest.skip("SQLite build without FTS5")
    service = make_service(fts=fts)
    fill(service)
    # "OR" would widen the result if it were interpreted; as a word it matches nothing.
    assert found(service, "parser OR credentials") == set()
    assert found(service, "NOT parser") == set()
    assert found(service, "pars*") == set()


def test_like_wildcards_are_literal(make_service: ServiceFactory) -> None:
    service = make_service(fts=False)
    service.add_entry("note", "Progress 100% done", "under_score and back\\slash")
    service.add_entry("note", "Other entry", "nothing special")
    assert found(service, "%") == {"Progress 100% done"}
    assert found(service, "_") == {"Progress 100% done"}
    assert found(service, "\\") == {"Progress 100% done"}
    assert found(service, "100%") == {"Progress 100% done"}
    assert found(service, "1_0") == set()


@pytest.mark.parametrize(
    ("query", "options"),
    [
        ("", {}),
        ("   ", {}),
        ("x" * 501, {}),
        (" ".join(["term"] * 33), {}),
        ("two\nlines", {}),
        ("nul\x00byte", {}),
        ("ok", {"engine": "regex"}),
        ("ok", {"kinds": ["nope"]}),
        ("ok", {"limit": 0}),
        ("ok", {"limit": 5000}),
        (None, {}),
    ],
)
def test_invalid_search_input_rejected(
    service: MemoryService, query: object, options: dict[str, object]
) -> None:
    with pytest.raises(ValidationError):
        service.search(query, **options)  # type: ignore[arg-type]


def test_engine_errors_are_translated_or_passed_on(
    service: MemoryService, monkeypatch: pytest.MonkeyPatch
) -> None:
    if not projects.fts_wanted():
        pytest.skip("SQLite build without FTS5")

    def refuse(*args: object, **kwargs: object) -> None:
        raise sqlite3.OperationalError('fts5: syntax error near ""')

    def fail(*args: object, **kwargs: object) -> None:
        raise sqlite3.OperationalError("disk I/O error (simulated)")

    monkeypatch.setattr(repository, "search_fts", refuse)
    with pytest.raises(ValidationError, match="cannot be used for full-text search"):
        service.search("anything")
    monkeypatch.setattr(repository, "search_fts", fail)
    with pytest.raises(sqlite3.OperationalError, match="disk I/O"):
        service.search("anything")  # real storage problems are never hidden
