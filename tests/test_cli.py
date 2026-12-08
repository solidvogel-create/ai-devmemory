"""Command-line interface, driven in-process (AC-M1-01, -02, -03, -04, -07)."""

from __future__ import annotations

import io
import json
import sqlite3
import sys
import types
from collections.abc import Callable
from contextlib import closing
from pathlib import Path

import pytest

from ai_devmemory import projects
from ai_devmemory.cli import main

Result = tuple[int, str, str]
Run = Callable[..., Result]


@pytest.fixture
def run(home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> Run:
    """Run the CLI against a temporary data home; returns (exit code, stdout, stderr)."""
    monkeypatch.setenv("AI_DEVMEMORY_HOME", str(home))

    def invoke(*arguments: str) -> Result:
        code = main(list(arguments))
        captured = capsys.readouterr()
        return code, captured.out, captured.err

    return invoke


@pytest.fixture
def demo(run: Run) -> Run:
    """The same runner with a project ``demo`` already created."""
    assert run("init", "demo", "--name", "Demo project")[0] == 0
    return run


def add(run: Run, *arguments: str) -> str:
    code, out, _ = run("add", *arguments, "-p", "demo")
    assert code == 0
    return out.strip()


# --- init / projects -------------------------------------------------------------


def test_init_creates_the_database(run: Run, home: Path) -> None:
    code, out, err = run("init", "demo")
    db_file = home / "projects" / "demo" / "memory.db"
    assert (code, err) == (0, "")
    assert db_file.is_file()
    assert str(db_file) in out
    with closing(sqlite3.connect(db_file)) as raw:
        assert raw.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone() == ("1",)


def test_init_refuses_existing_project_without_force(demo: Run, home: Path) -> None:
    add(demo, "note", "Keep me")
    code, out, err = demo("init", "demo")
    assert (code, out) == (5, "")
    assert "already exists" in err
    assert demo("list", "-p", "demo")[1].count("Keep me") == 1

    code, out, _ = demo("init", "demo", "--force")
    assert code == 0
    assert "previous database was kept as" in out
    assert demo("list", "-p", "demo")[1] == ""
    backups = [p.name for p in (home / "projects" / "demo").iterdir() if ".bak-" in p.name]
    assert len(backups) == 1


@pytest.mark.parametrize("slug", ["../outside", "Upper", "a/b", "a\\b", "nul", "x" * 65, ".."])
def test_init_rejects_invalid_slugs(run: Run, home: Path, slug: str) -> None:
    code, out, err = run("init", slug)
    assert (code, out) == (3, "")
    assert err.startswith("error: project slug")
    assert not home.exists()


def test_projects_lists_slugs(run: Run) -> None:
    assert run("projects") == (0, "", "")
    run("init", "beta")
    run("init", "alpha")
    assert run("projects")[1] == "alpha\nbeta\n"


def test_relative_data_home_is_refused(run: Run, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_DEVMEMORY_HOME", "relative/dir")
    code, _, err = run("init", "demo")
    assert code == 3
    assert "must be an absolute path" in err


# --- entries ---------------------------------------------------------------------


def test_add_show_update_delete_restore(demo: Run) -> None:
    entry_id = add(demo, "decision", "Use SQLite", "--body", "Local file", "--tag", "storage")
    assert len(entry_id) == 36

    code, out, _ = demo("show", entry_id[:8], "-p", "demo")
    assert code == 0
    assert f"id:       {entry_id}" in out
    assert "status:   proposed" in out
    assert out.endswith("\n\nLocal file\n")

    code, out, _ = demo(
        "update", entry_id, "-p", "demo", "--status", "accepted", "--note", "agreed", "--pin"
    )
    assert code == 0
    assert "status:   accepted" in out
    assert "version:  2" in out
    assert "pinned:   yes" in out

    code, out, _ = demo("list", "-p", "demo")
    assert out == f"{entry_id[:8]}  decision     accepted     p2*  Use SQLite  [storage]\n"

    code, out, _ = demo("delete", entry_id, "-p", "demo")
    assert code == 0
    assert out.startswith(f"Deleted {entry_id}")
    assert demo("list", "-p", "demo")[1] == ""
    assert demo("show", entry_id, "-p", "demo")[0] == 4
    assert demo("show", entry_id, "-p", "demo", "--include-deleted")[0] == 0
    assert "(deleted)" in demo("list", "-p", "demo", "--include-deleted")[1]
    assert demo("delete", entry_id, "-p", "demo")[0] == 5

    assert demo("restore", entry_id, "-p", "demo") == (0, f"Restored {entry_id}\n", "")
    assert demo("restore", entry_id, "-p", "demo")[0] == 5


def test_json_output(demo: Run) -> None:
    code, out, _ = demo("add", "task", "Write tests", "-p", "demo", "--json", "--priority", "1")
    created = json.loads(out)
    assert (code, created["kind"], created["status"], created["priority"]) == (0, "task", "open", 1)

    shown = json.loads(demo("show", created["id"], "-p", "demo", "--json")[1])
    assert shown == created
    listed = json.loads(demo("list", "-p", "demo", "--json")[1])
    assert listed == [created]
    updated = json.loads(
        demo("update", created["id"], "-p", "demo", "--json", "--add-tag", "ci")[1]
    )
    assert (updated["version"], updated["tags"]) == (2, ["ci"])
    hits = json.loads(demo("search", "tests", "-p", "demo", "--json", "--engine", "like")[1])
    assert [(hit["engine"], hit["entry"]["id"]) for hit in hits] == [("like", created["id"])]


def test_update_options(demo: Run) -> None:
    entry_id = add(demo, "task", "Task", "--tag", "a", "--tag", "b", "--pin")
    code, out, _ = demo(
        "update",
        entry_id,
        "-p",
        "demo",
        "--json",
        "--title",
        "Renamed",
        "--unpin",
        "--tag",
        "x",
        "--remove-tag",
        "x",
        "--add-tag",
        "y",
        "--category",
        "ops",
        "--review-after",
        "2026-06-30T00:00:00Z",
        "--verified",
    )
    entry = json.loads(out)
    assert code == 0
    assert (entry["title"], entry["pinned"], entry["tags"], entry["category"]) == (
        "Renamed",
        False,
        ["y"],
        "ops",
    )
    assert entry["review_after"] == "2026-06-30T00:00:00Z"
    assert entry["verified_at"] == entry["updated_at"]

    cleared = json.loads(
        demo("update", entry_id, "-p", "demo", "--json", "--clear-review-after")[1]
    )
    assert cleared["review_after"] is None
    assert demo("update", entry_id, "-p", "demo", "--title", "Renamed")[0] == 3  # nothing changes


def test_expected_version_conflict(demo: Run) -> None:
    entry_id = add(demo, "note", "Shared")
    assert demo("update", entry_id, "-p", "demo", "--title", "A", "--expect-version", "1")[0] == 0
    code, _, err = demo("update", entry_id, "-p", "demo", "--title", "B", "--expect-version", "1")
    assert code == 5
    assert "is at version 2, expected 1" in err
    assert demo("delete", entry_id, "-p", "demo", "--expect-version", "1")[0] == 5


def test_list_filters(demo: Run) -> None:
    add(demo, "task", "First task", "--tag", "a")
    add(demo, "bug", "A bug", "--tag", "a", "--tag", "b")
    add(demo, "note", "A note")
    assert demo("list", "-p", "demo", "--kind", "bug")[1].count("\n") == 1
    assert demo("list", "-p", "demo", "--kind", "bug", "--kind", "task")[1].count("\n") == 2
    assert demo("list", "-p", "demo", "--status", "open")[1].count("\n") == 2
    assert demo("list", "-p", "demo", "--tag", "a", "--tag", "b")[1].count("\n") == 1
    assert demo("list", "-p", "demo", "--limit", "1")[1].count("\n") == 1
    assert demo("list", "-p", "demo", "--status", "nope")[0] == 3
    assert demo("list", "-p", "demo", "--limit", "0")[0] == 3


def test_body_from_file_and_stdin(
    demo: Run, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    body_file = tmp_path / "body.txt"
    body_file.write_bytes("Zeile eins\r\nZeile zwei äöü\n".encode())
    entry_id = add(demo, "note", "From file", "--body-file", str(body_file))
    shown = json.loads(demo("show", entry_id, "-p", "demo", "--json")[1])
    assert shown["body"] == "Zeile eins\nZeile zwei äöü\n"

    monkeypatch.setattr(sys, "stdin", types.SimpleNamespace(buffer=io.BytesIO(b"from stdin")))
    entry_id = add(demo, "note", "From stdin", "--body-file", "-")
    assert json.loads(demo("show", entry_id, "-p", "demo", "--json")[1])["body"] == "from stdin"


def test_body_file_problems(demo: Run, tmp_path: Path) -> None:
    code, _, err = demo("add", "note", "x", "-p", "demo", "--body-file", str(tmp_path / "missing"))
    assert code == 3
    assert "cannot read body file" in err

    binary = tmp_path / "binary.bin"
    binary.write_bytes(b"\xff\xfe\x00\x01")
    code, _, err = demo("add", "note", "x", "-p", "demo", "--body-file", str(binary))
    assert (code, "not UTF-8" in err) == (3, True)

    huge = tmp_path / "huge.txt"
    huge.write_bytes(b"x" * (10 * 1024 * 1024))
    code, _, err = demo("add", "note", "x", "-p", "demo", "--body-file", str(huge))
    assert (code, "too long" in err) == (3, True)
    assert demo("list", "-p", "demo")[1] == ""


def test_project_selection(demo: Run, monkeypatch: pytest.MonkeyPatch) -> None:
    code, _, err = demo("list")
    assert code == 3
    assert "no project given" in err

    monkeypatch.setenv("AI_DEVMEMORY_PROJECT", "demo")
    assert demo("add", "note", "Via environment")[0] == 0
    assert "Via environment" in demo("list")[1]

    code, _, err = demo("list", "-p", "missing")
    assert code == 4
    assert "does not exist" in err
    assert demo("list", "-p", "../outside")[0] == 3


def test_actor_from_option_and_environment(demo: Run, monkeypatch: pytest.MonkeyPatch) -> None:
    first = json.loads(demo("add", "note", "One", "-p", "demo", "--json", "--actor", "agent-a")[1])
    monkeypatch.setenv("AI_DEVMEMORY_ACTOR", "agent-b")
    second = json.loads(demo("add", "note", "Two", "-p", "demo", "--json")[1])
    assert (first["author"], second["author"]) == ("agent-a", "agent-b")
    assert demo("add", "note", "Three", "-p", "demo", "--actor", "bad\nactor")[0] == 3


def test_validation_errors_use_exit_code_3(demo: Run) -> None:
    assert demo("add", "note", "", "-p", "demo")[0] == 3
    assert demo("add", "note", "x", "-p", "demo", "--status", "done")[0] == 3
    assert demo("add", "note", "x", "-p", "demo", "--tag", "Bad Tag")[0] == 3
    assert demo("add", "note", "x", "-p", "demo", "--review-after", "soon")[0] == 3
    assert demo("show", "short", "-p", "demo")[0] == 3
    assert demo("show", "deadbeef", "-p", "demo")[0] == 4
    assert demo("list", "-p", "demo")[1] == ""


@pytest.mark.parametrize(
    "arguments",
    [
        ["add", "instruction", "x", "-p", "demo"],
        ["add", "note"],
        ["add", "note", "x", "--priority", "9"],
        ["add", "note", "x", "--body", "a", "--body-file", "b"],
        ["update", "x", "--pin", "--unpin"],
        ["search"],
        ["export", "--format", "xml"],
        ["doctor", "--max-age-hours", "soon"],
        ["frobnicate"],
    ],
)
def test_usage_errors_use_exit_code_2(run: Run, arguments: list[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        run(*arguments)
    assert exit_info.value.code == 2


def test_secret_warning_goes_to_stderr(demo: Run) -> None:
    secret = "gh" + "p_" + "a" * 36  # assembled so that no token-shaped text is committed
    code, out, err = demo("add", "note", "Deploy", "-p", "demo", "--body", f"token {secret}")
    assert code == 0
    assert len(out.strip()) == 36
    assert err.startswith("warning: the entry looks like it contains a GitHub token")
    assert secret not in err


# --- search ----------------------------------------------------------------------


def test_search(demo: Run) -> None:
    add(demo, "bug", "Parser crashes", "--body", "empty input")
    add(demo, "task", "Write parser tests")
    add(demo, "note", "Unrelated")
    for engine in ("auto", "like"):
        out = demo("search", "parser", "-p", "demo", "--engine", engine)[1]
        assert out.count("\n") == 2
        assert "Unrelated" not in out
    assert demo("search", "parser", "empty", "-p", "demo")[1].count("\n") == 1
    assert demo("search", "parser", "-p", "demo", "--kind", "task")[1].count("\n") == 1
    assert demo("search", "parser", "-p", "demo", "--limit", "1")[1].count("\n") == 1
    assert demo("search", "parser OR unrelated", "-p", "demo") == (0, "", "")
    assert demo("search", '"', "-p", "demo")[0] in (0, 3)
    assert demo("search", "x" * 501, "-p", "demo")[0] == 3


# --- export / import -------------------------------------------------------------


def test_export_and_import(demo: Run, tmp_path: Path) -> None:
    add(demo, "decision", "Use SQLite", "--body", "Local file")
    code, text, _ = demo("export", "-p", "demo")
    document = json.loads(text)
    assert (code, document["format_version"], len(document["entries"])) == (0, 1, 1)
    assert demo("export", "-p", "demo")[1] == text  # deterministic

    target = tmp_path / "export.json"
    code, out, _ = demo("export", "-p", "demo", "--output", str(target))
    assert code == 0
    assert target.read_bytes() == text.encode("utf-8")
    code, _, err = demo("export", "-p", "demo", "--output", str(target))
    assert (code, "already exists" in err) == (5, True)
    assert demo("export", "-p", "demo", "--output", str(target), "--force")[0] == 0
    assert [p.name for p in tmp_path.iterdir() if p.name.endswith(".tmp")] == []

    # A file of the user that happens to be called like a temporary file is left alone.
    bystander = tmp_path / "export.json.tmp"
    bystander.write_text("mine", encoding="utf-8")
    assert demo("export", "-p", "demo", "--output", str(target), "--force")[0] == 0
    assert bystander.read_text(encoding="utf-8") == "mine"
    bystander.unlink()

    markdown = demo("export", "-p", "demo", "--format", "markdown")[1]
    assert markdown.startswith("# Demo project\n")
    assert "### Use SQLite" in markdown

    code, _, err = demo("import", str(target))
    assert (code, "never overwrites" in err) == (5, True)
    code, out, _ = demo("import", str(target), "--as", "copy")
    assert code == 0
    assert "Imported project 'copy' with 1 entries" in out
    assert demo("projects")[1] == "copy\ndemo\n"
    assert "Use SQLite" in demo("list", "-p", "copy")[1]


def test_import_of_invalid_file(run: Run, tmp_path: Path, home: Path) -> None:
    broken = tmp_path / "broken.json"
    broken.write_bytes(b"{not json")
    code, _, err = run("import", str(broken))
    assert (code, err) == (3, "error: import file is not valid JSON\n")
    assert run("import", str(tmp_path / "missing.json"))[0] == 3
    assert not home.exists()


# --- doctor / storage problems ---------------------------------------------------


def test_doctor_healthy(demo: Run) -> None:
    add(demo, "note", "Something")
    code, out, _ = demo("doctor", "-p", "demo")
    assert code == 0
    assert out.endswith("status         OK\n")
    for name in ("schema", "integrity", "foreign_keys", "search_index", "entries", "last_write"):
        assert f"ok    {name}" in out

    report = json.loads(demo("doctor", "-p", "demo", "--json", "--max-age-hours", "1")[1])
    assert report["ok"] is True
    assert [check["name"] for check in report["checks"]][:2] == ["schema", "integrity"]


def test_doctor_reports_stale_memory_with_exit_code_1(run: Run, home: Path) -> None:
    projects.init_project(home, "old", clock=lambda: "2020-01-01T00:00:00Z")
    assert run("doctor", "-p", "old")[0] == 0
    code, out, _ = run("doctor", "-p", "old", "--max-age-hours", "24")
    assert code == 1
    assert "FAIL  last_write" in out
    assert out.endswith("status         PROBLEMS FOUND\n")
    report = json.loads(run("doctor", "-p", "old", "--max-age-hours", "24", "--json")[1])
    assert report["ok"] is False
    assert run("doctor", "-p", "old", "--max-age-hours", "0")[0] == 3


def test_storage_problems_use_exit_code_6(demo: Run, home: Path) -> None:
    db_file = home / "projects" / "demo" / "memory.db"
    with closing(sqlite3.connect(db_file)) as raw:
        raw.execute("UPDATE meta SET value = '99' WHERE key = 'schema_version'")
        raw.commit()
    code, out, err = demo("list", "-p", "demo")
    assert (code, out) == (6, "")
    assert "newer than this tool" in err

    for side_file in db_file.parent.glob("memory.db-*"):
        side_file.unlink()
    db_file.write_bytes(b"this is not a database" * 100)
    code, out, err = demo("doctor", "-p", "demo")
    assert (code, out) == (6, "")
    assert err.startswith("error: storage problem:")


def test_database_constraint_violation_is_reported_not_raised(
    demo: Run, monkeypatch: pytest.MonkeyPatch
) -> None:
    fixed = "aaaaaaaa-0000-4000-8000-000000000001"
    monkeypatch.setattr("uuid.uuid4", lambda: fixed)
    assert demo("add", "note", "One", "-p", "demo")[0] == 0
    code, _, err = demo("add", "note", "Two", "-p", "demo")
    assert code == 3
    assert err.startswith("error: rejected by the database")


def test_output_survives_a_legacy_console_encoding(demo: Run) -> None:
    entry_id = add(demo, "note", "Grüße 世界 🚀")
    assert "Grüße 世界 🚀" in demo("show", entry_id, "-p", "demo")[1]
