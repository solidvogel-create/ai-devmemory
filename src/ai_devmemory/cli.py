"""Command-line entry point.

M0 scope: ``--version`` and ``env`` (environment check). Memory commands arrive in M1.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from ai_devmemory import __version__
from ai_devmemory.environment import check_environment


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-devmemory",
        description="Local-first project memory for AI-assisted development (M0 preview).",
    )
    parser.add_argument("--version", action="version", version=f"ai-devmemory {__version__}")
    commands = parser.add_subparsers(dest="command", metavar="COMMAND")
    commands.add_parser("env", help="check Python and SQLite capabilities")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "env":
        report = check_environment()
        sys.stdout.write("\n".join(report.as_lines()) + "\n")
        return 0 if report.ok else 1
    parser.print_help()
    return 0
