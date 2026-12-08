"""Command-line interface.

Exit codes: 0 success · 1 doctor found problems · 2 usage error (argparse) ·
3 invalid input · 4 not found · 5 conflict (exists / changed / ambiguous) ·
6 storage problem (database or file system).
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import sqlite3
import sys
import tempfile
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path

from ai_devmemory import __version__, exchange, models, paths, projects
from ai_devmemory.doctor import run_checks
from ai_devmemory.environment import check_environment
from ai_devmemory.errors import ConflictError, DevMemoryError, ValidationError
from ai_devmemory.models import Entry
from ai_devmemory.service import SEARCH_ENGINES, MemoryService, entry_warnings, unique_strings

ENV_PROJECT = "AI_DEVMEMORY_PROJECT"
ENV_ACTOR = "AI_DEVMEMORY_ACTOR"
_BODY_READ_LIMIT = models.MAX_BODY * 4 + 4


def _out(text: str) -> None:
    sys.stdout.write(text + "\n")


def _err(text: str) -> None:
    sys.stderr.write(text + "\n")


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True)


def _slug(args: argparse.Namespace) -> str:
    slug = args.project or os.environ.get(ENV_PROJECT, "")
    if not slug:
        raise ValidationError(f"no project given: use --project SLUG or set {ENV_PROJECT}")
    return str(slug)


def _actor(args: argparse.Namespace) -> str:
    return str(args.actor or os.environ.get(ENV_ACTOR, "") or "cli")


@contextlib.contextmanager
def _service(args: argparse.Namespace) -> Iterator[MemoryService]:
    connection = projects.open_project(paths.data_home(), _slug(args))
    try:
        yield MemoryService(connection, actor=_actor(args))
    finally:
        connection.close()


def _read_body(args: argparse.Namespace) -> str | None:
    """Body text from --body, --body-file PATH or --body-file - (stdin)."""
    if args.body_file is None:
        return None if args.body is None else str(args.body)
    try:
        if args.body_file == "-":
            data = sys.stdin.buffer.read(_BODY_READ_LIMIT)
        else:
            with Path(args.body_file).open("rb") as handle:
                data = handle.read(_BODY_READ_LIMIT)
    except OSError as error:
        raise ValidationError(f"cannot read body file: {error.strerror}") from None
    if len(data) >= _BODY_READ_LIMIT:
        raise ValidationError(f"body is too long (max {models.MAX_BODY} characters)")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValidationError("body file is not UTF-8 text") from None


def _line(entry: Entry) -> str:
    flags = ("*" if entry.pinned else "") + ("(deleted)" if entry.deleted_at else "")
    tags = f"  [{', '.join(entry.tags)}]" if entry.tags else ""
    return (
        f"{entry.id[:8]}  {entry.kind:<11}  {entry.status:<11}  p{entry.priority}{flags}"
        f"  {entry.title}{tags}"
    )


def _detail(entry: Entry) -> str:
    rows = [
        ("id", entry.id),
        ("kind", entry.kind),
        ("status", entry.status),
        ("priority", str(entry.priority)),
        ("pinned", "yes" if entry.pinned else "no"),
        ("category", entry.category or "-"),
        ("tags", ", ".join(entry.tags) or "-"),
        ("author", entry.author or "-"),
        ("created", entry.created_at),
        ("updated", entry.updated_at),
        ("verified", entry.verified_at or "-"),
        ("review", entry.review_after or "-"),
        ("deleted", entry.deleted_at or "-"),
        ("version", str(entry.version)),
        ("title", entry.title),
    ]
    text = "\n".join(f"{name + ':':<10}{value}" for name, value in rows)
    return f"{text}\n\n{entry.body}" if entry.body else text


def _report(entry: Entry, args: argparse.Namespace, *, short: bool = False) -> None:
    for warning in entry_warnings(entry):
        _err(f"warning: {warning}")
    if args.json:
        _out(_json(entry.to_dict()))
    else:
        _out(entry.id if short else _detail(entry))


# --- command handlers ------------------------------------------------------------


def _cmd_env(args: argparse.Namespace) -> int:
    report = check_environment()
    _out("\n".join(report.as_lines()))
    return 0 if report.ok else 1


def _cmd_init(args: argparse.Namespace) -> int:
    db_file, backup = projects.init_project(
        paths.data_home(),
        args.slug,
        args.name,
        args.description,
        force=args.force,
        actor=_actor(args),
    )
    _out(f"Initialized project {args.slug!r} at {db_file}")
    if backup is not None:
        _out(f"The previous database was kept as {backup}")
    return 0


def _cmd_projects(args: argparse.Namespace) -> int:
    for slug in projects.list_projects(paths.data_home()):
        _out(slug)
    return 0


def _cmd_add(args: argparse.Namespace) -> int:
    with _service(args) as service:
        entry = service.add_entry(
            args.kind,
            args.title,
            _read_body(args) or "",
            status=args.status,
            priority=args.priority,
            pinned=args.pin,
            category=args.category,
            tags=unique_strings(args.tag),
            review_after=args.review_after,
        )
    _report(entry, args, short=True)
    return 0


def _cmd_show(args: argparse.Namespace) -> int:
    with _service(args) as service:
        entry = service.get_entry(args.id, include_deleted=args.include_deleted)
    _out(_json(entry.to_dict()) if args.json else _detail(entry))
    return 0


def _cmd_list(args: argparse.Namespace) -> int:
    with _service(args) as service:
        entries = service.list_entries(
            kinds=unique_strings(args.kind),
            statuses=unique_strings(args.status),
            tags=unique_strings(args.tag),
            include_deleted=args.include_deleted,
            limit=args.limit,
        )
    if args.json:
        _out(_json([entry.to_dict() for entry in entries]))
    else:
        for entry in entries:
            _out(_line(entry))
    return 0


def _cmd_update(args: argparse.Namespace) -> int:
    pinned = True if args.pin else False if args.unpin else None
    with _service(args) as service:
        entry = service.update_entry(
            args.id,
            title=args.title,
            body=_read_body(args),
            status=args.status,
            priority=args.priority,
            pinned=pinned,
            category=args.category,
            tags=None if args.tag is None else unique_strings(args.tag),
            add_tags=unique_strings(args.add_tag),
            remove_tags=unique_strings(args.remove_tag),
            review_after=args.review_after,
            clear_review_after=args.clear_review_after,
            verified=args.verified,
            expect_version=args.expect_version,
            note=args.note,
        )
    _report(entry, args)
    return 0


def _cmd_delete(args: argparse.Namespace) -> int:
    with _service(args) as service:
        entry = service.delete_entry(args.id, expect_version=args.expect_version)
    _out(f"Deleted {entry.id} (restore with: restore {entry.id[:8]})")
    return 0


def _cmd_restore(args: argparse.Namespace) -> int:
    with _service(args) as service:
        entry = service.restore_entry(args.id, expect_version=args.expect_version)
    _out(f"Restored {entry.id}")
    return 0


def _cmd_search(args: argparse.Namespace) -> int:
    with _service(args) as service:
        hits = service.search(
            " ".join(args.query),
            kinds=unique_strings(args.kind),
            limit=args.limit,
            engine=args.engine,
        )
    if args.json:
        _out(
            _json(
                [
                    {"engine": hit.engine, "rank": hit.rank, "entry": hit.entry.to_dict()}
                    for hit in hits
                ]
            )
        )
    else:
        for hit in hits:
            _out(_line(hit.entry))
    return 0


def _cmd_export(args: argparse.Namespace) -> int:
    connection = projects.open_project(paths.data_home(), _slug(args))
    with contextlib.closing(connection):
        data = exchange.export_data(connection)
    text = exchange.render_json(data) if args.format == "json" else exchange.render_markdown(data)
    if args.output is None:
        sys.stdout.write(text)
        return 0
    target = Path(args.output)
    if target.exists() and not args.force:
        raise ConflictError(f"{target} already exists; use --force to replace it")
    handle, name = tempfile.mkstemp(prefix=target.name + ".", suffix=".tmp", dir=target.parent)
    temporary = Path(name)
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(text.encode("utf-8"))
        try:
            paths.move_into_place(temporary, target, overwrite=args.force)
        except FileExistsError:
            raise ConflictError(f"{target} already exists; use --force to replace it") from None
    finally:
        temporary.unlink(missing_ok=True)
    _out(f"Exported project {_slug(args)!r} to {target}")
    return 0


def _cmd_import(args: argparse.Namespace) -> int:
    slug, db_file, count = exchange.import_file(
        paths.data_home(), Path(args.file), slug=args.as_slug, actor=_actor(args)
    )
    _out(f"Imported project {slug!r} with {count} entries at {db_file}")
    return 0


def _cmd_doctor(args: argparse.Namespace) -> int:
    connection = projects.open_project(paths.data_home(), _slug(args))
    with contextlib.closing(connection):
        checks = run_checks(connection, max_age_hours=args.max_age_hours)
    healthy = all(check.ok for check in checks)
    if args.json:
        _out(
            _json(
                {
                    "ok": healthy,
                    "checks": [
                        {"name": check.name, "ok": check.ok, "detail": check.detail}
                        for check in checks
                    ],
                }
            )
        )
    else:
        for check in checks:
            _out(f"{'ok  ' if check.ok else 'FAIL'}  {check.name:<13} {check.detail}")
        _out("status         " + ("OK" if healthy else "PROBLEMS FOUND"))
    return 0 if healthy else 1


# --- parser ----------------------------------------------------------------------


def _entry_fields(parser: argparse.ArgumentParser) -> None:
    body = parser.add_mutually_exclusive_group()
    body.add_argument("--body", help="entry text")
    body.add_argument("--body-file", metavar="PATH", help="read the text from a file ('-' = stdin)")
    parser.add_argument("--status", help="status (allowed values depend on the kind)")
    parser.add_argument("--priority", type=int, choices=range(4), help="0 = critical ... 3 = low")
    parser.add_argument("--category", help="free category label")
    parser.add_argument("--review-after", metavar="UTC", help="e.g. 2026-06-30T00:00:00Z")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-devmemory",
        description="Local-first project memory for AI-assisted development.",
        epilog=f"Data directory: ${paths.ENV_HOME} or the per-user data directory of the OS.",
    )
    parser.add_argument("--version", action="version", version=f"ai-devmemory {__version__}")
    commands = parser.add_subparsers(dest="command", metavar="COMMAND")

    actor = argparse.ArgumentParser(add_help=False)
    actor.add_argument("--actor", help=f"who is writing (default: ${ENV_ACTOR} or 'cli')")
    project = argparse.ArgumentParser(add_help=False, parents=[actor])
    project.add_argument(
        "-p", "--project", metavar="SLUG", help=f"project (default: ${ENV_PROJECT})"
    )
    as_json = argparse.ArgumentParser(add_help=False)
    as_json.add_argument("--json", action="store_true", help="machine-readable output")
    versioned = argparse.ArgumentParser(add_help=False)
    versioned.add_argument(
        "--expect-version", type=int, metavar="N", help="fail if the entry is not at version N"
    )

    def command(
        name: str,
        handler: Callable[[argparse.Namespace], int],
        help_text: str,
        parents: Sequence[argparse.ArgumentParser] = (),
    ) -> argparse.ArgumentParser:
        sub = commands.add_parser(
            name, help=help_text, description=help_text, parents=list(parents)
        )
        sub.set_defaults(handler=handler)
        return sub

    command("env", _cmd_env, "check Python and SQLite capabilities")

    sub = command("init", _cmd_init, "create a new project", [actor])
    sub.add_argument("slug", help="project name: a-z, 0-9 and '-'")
    sub.add_argument("--name", help="display name (default: the slug)")
    sub.add_argument("--description", default="", help="what the project is about")
    sub.add_argument(
        "--force",
        action="store_true",
        help="start over if the project exists (the old database is kept as a backup file)",
    )

    command("projects", _cmd_projects, "list projects")

    sub = command("add", _cmd_add, "add an entry; prints its id", [project, as_json])
    sub.add_argument("kind", choices=models.KINDS, metavar="KIND", help=", ".join(models.KINDS))
    sub.add_argument("title")
    _entry_fields(sub)
    sub.set_defaults(priority=2, category="")
    sub.add_argument("--pin", action="store_true", help="always prefer this entry")
    sub.add_argument("--tag", action="append", metavar="TAG", help="repeatable")

    sub = command("show", _cmd_show, "show one entry", [project, as_json])
    sub.add_argument("id", help="entry id or a unique prefix (min. 8 characters)")
    sub.add_argument("--include-deleted", action="store_true")

    sub = command("list", _cmd_list, "list entries, newest change first", [project, as_json])
    sub.add_argument("--kind", action="append", choices=models.KINDS, metavar="KIND")
    sub.add_argument("--status", action="append", metavar="STATUS")
    sub.add_argument("--tag", action="append", metavar="TAG", help="entries must have every tag")
    sub.add_argument("--include-deleted", action="store_true")
    sub.add_argument("--limit", type=int)

    sub = command("update", _cmd_update, "change an entry", [project, as_json, versioned])
    sub.add_argument("id")
    sub.add_argument("--title")
    _entry_fields(sub)
    pin = sub.add_mutually_exclusive_group()
    pin.add_argument("--pin", action="store_true")
    pin.add_argument("--unpin", action="store_true")
    sub.add_argument("--tag", action="append", metavar="TAG", help="replace all tags (repeatable)")
    sub.add_argument("--add-tag", action="append", metavar="TAG")
    sub.add_argument("--remove-tag", action="append", metavar="TAG")
    sub.add_argument("--clear-review-after", action="store_true")
    sub.add_argument("--verified", action="store_true", help="mark as still true as of now")
    sub.add_argument("--note", default="", help="why this change was made (kept in the history)")

    sub = command(
        "delete", _cmd_delete, "soft-delete an entry (history is kept)", [project, versioned]
    )
    sub.add_argument("id")
    sub = command("restore", _cmd_restore, "undo a delete", [project, versioned])
    sub.add_argument("id")

    sub = command("search", _cmd_search, "search titles and texts", [project, as_json])
    sub.add_argument("query", nargs="+", help="every word must occur")
    sub.add_argument("--kind", action="append", choices=models.KINDS, metavar="KIND")
    sub.add_argument("--limit", type=int, default=20)
    sub.add_argument("--engine", choices=SEARCH_ENGINES, default="auto")

    sub = command("export", _cmd_export, "export the project as JSON or Markdown", [project])
    sub.add_argument("--format", choices=("json", "markdown"), default="json")
    sub.add_argument("--output", metavar="FILE", help="write to a file instead of stdout")
    sub.add_argument("--force", action="store_true", help="replace an existing output file")

    sub = command("import", _cmd_import, "create a new project from a JSON export", [actor])
    sub.add_argument("file")
    sub.add_argument("--as", dest="as_slug", metavar="SLUG", help="import under another name")

    sub = command("doctor", _cmd_doctor, "check the health of a project", [project, as_json])
    sub.add_argument(
        "--max-age-hours",
        type=float,
        metavar="H",
        help="fail if nothing was written for longer than H hours",
    )
    return parser


def _use_utf8() -> None:
    """Make output independent of the console code page (matters on Windows)."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            with contextlib.suppress(OSError, ValueError):
                reconfigure(encoding="utf-8", errors="replace")


def main(argv: Sequence[str] | None = None) -> int:
    _use_utf8()
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    try:
        return int(args.handler(args))
    except DevMemoryError as error:
        _err(f"error: {error}")
        return error.exit_code
    except sqlite3.IntegrityError as error:
        _err(f"error: rejected by the database: {error}")
        return ValidationError.exit_code
    except (sqlite3.Error, OSError) as error:
        _err(f"error: storage problem: {error}")
        return 6
