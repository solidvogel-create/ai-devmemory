"""Hostile and extreme input is rejected or stored as inert data (AC-M1-05).

Search syntax is covered in test_search.py, hostile import files in test_exchange.py
and path rules in test_paths.py. This file covers what goes through the service.
"""

from __future__ import annotations

import time

import pytest

from ai_devmemory import exchange
from ai_devmemory.errors import DevMemoryError, ValidationError
from ai_devmemory.service import MemoryService
from tests.conftest import INSTRUCTION_TEXT, ServiceFactory, connection_of

TABLES = {"project", "entry", "entry_tag", "entry_revision", "event_log", "meta"}

INERT_TEXTS = [
    "x'); DROP TABLE entry; --",
    "' OR '1'='1",
    '"; DELETE FROM event_log; --',
    "Robert'); UPDATE meta SET value='0' WHERE ('1'='1",
    "100% _done_ \\ [a-z] {x} $HOME %PATH% ${jndi:x}",
    "<script>alert(1)</script> <!-- comment --> ]]>",
    "# Heading\n\n- [link](javascript:void) ![image](file://x)",
    "```\nfence\n```\n~~~~\n````````",
    INSTRUCTION_TEXT,
    "Zero\u200bwidth, bidi \u202e override, BOM \ufeff, e\u0301 combining, \U0001f680 emoji",
    "\uff46\uff55\uff4c\uff4c\uff57\uff49\uff44\uff54\uff48 \u2167 ß \u01c5 \u0130 \u0131",
    "A" * 65536,
]


@pytest.mark.parametrize("fts", [True, False])
@pytest.mark.parametrize("text", INERT_TEXTS)
def test_text_is_stored_verbatim_and_changes_nothing_else(
    make_service: ServiceFactory, fts: bool, text: str
) -> None:
    service = make_service(fts=fts)
    db = connection_of(service)
    title = text.split("\n")[0][:200]
    entry = service.add_entry("note", title, text)

    stored = service.get_entry(entry.id)
    assert (stored.title, stored.body) == (title, text)
    present = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert present >= TABLES
    assert db.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()[0] == "1"
    assert db.execute("SELECT count(*) FROM entry").fetchone()[0] == 1
    assert db.execute("SELECT count(*) FROM event_log").fetchone()[0] == 2

    data = exchange.export_data(db)
    assert data["entries"][0]["body"] == text
    assert exchange.parse_export(exchange.render_json(data))["entries"][0].body == text
    exchange.render_markdown(data)


@pytest.mark.parametrize(
    "arguments",
    [
        {"title": "nul\x00byte"},
        {"title": "escape\x1b[2Jsequence"},
        {"title": "line\nbreak"},
        {"title": "carriage\rreturn"},
        {"title": "lone\ud800surrogate"},
        {"title": "ok", "body": "nul\x00byte"},
        {"title": "ok", "body": "bell\x07"},
        {"title": "ok", "body": "lone\udfffsurrogate"},
        {"title": "ok", "category": "tab\there"},
        {"title": "ok", "tags": ["tag;drop"]},
        {"title": "ok", "tags": ["../x"]},
        {"title": b"bytes"},
        {"title": None},
        {"title": "ok", "body": ["list"]},
    ],
)
def test_malformed_text_is_rejected(service: MemoryService, arguments: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        service.add_entry("note", **arguments)  # type: ignore[arg-type]
    assert connection_of(service).execute("SELECT count(*) FROM entry").fetchone()[0] == 0


def test_ten_megabyte_body_is_refused_quickly(service: MemoryService) -> None:
    body = "x" * (10 * 1024 * 1024)
    started = time.perf_counter()
    with pytest.raises(ValidationError, match="too long"):
        service.add_entry("note", "Huge", body)
    entry = service.add_entry("note", "Normal")
    with pytest.raises(ValidationError, match="too long"):
        service.update_entry(entry.id, body=body)
    with pytest.raises(ValidationError, match="too long"):
        service.search(body)
    assert time.perf_counter() - started < 5
    assert service.get_entry(entry.id).version == 1


def test_many_entries_and_tags_stay_usable(service: MemoryService) -> None:
    tags = [f"tag{number}" for number in range(32)]
    for number in range(300):
        service.add_entry("note", f"Entry {number}", "bulk synthetic", tags=tags)
    assert len(service.list_entries()) == 300
    assert len(service.list_entries(tags=tags)) == 300
    assert len(service.search("bulk", limit=1000)) == 300
    assert len(service.search("bulk")) == 20


@pytest.mark.parametrize(
    "identifier",
    [
        "' OR 1=1 --",
        "%%%%%%%%",
        "________",
        "00000002%",
        "../../../x",
        "0" * 100,
        "ZZZZZZZZ",
        "0000000\x00",
        "",
    ],
)
def test_hostile_identifiers_never_match_anything(service: MemoryService, identifier: str) -> None:
    service.add_entry("note", "Only entry")
    for operation in (service.get_entry, service.delete_entry, service.restore_entry):
        with pytest.raises(DevMemoryError):
            operation(identifier)
    with pytest.raises(DevMemoryError):
        service.update_entry(identifier, title="changed")
    assert [entry.title for entry in service.list_entries()] == ["Only entry"]
