"""The core is local-only (AC-M1-06, ADR-0002, threat T6).

Two independent proofs: the whole suite runs with sockets blocked (see the autouse
fixture in conftest.py), and the source code does not import anything that could open a
connection, start a process or execute stored content.
"""

from __future__ import annotations

import ast
import socket
import sys

import pytest

from tests.conftest import REPO_ROOT

SOURCE = REPO_ROOT / "src" / "ai_devmemory"
FORBIDDEN_MODULES = {
    "asyncio",
    "ctypes",
    "ftplib",
    "http",
    "imaplib",
    "marshal",
    "multiprocessing",
    "pickle",
    "poplib",
    "shelve",
    "smtplib",
    "socket",
    "socketserver",
    "ssl",
    "subprocess",
    "telnetlib",
    "urllib",
    "webbrowser",
    "xmlrpc",
}
FORBIDDEN_CALLS = {"eval", "exec", "compile", "__import__"}


def source_files() -> list[str]:
    return sorted(str(path.relative_to(REPO_ROOT)) for path in SOURCE.rglob("*.py"))


def test_sockets_are_blocked_during_tests() -> None:
    with pytest.raises(AssertionError, match="network access attempted"):
        socket.socket()
    with pytest.raises(AssertionError, match="network access attempted"):
        socket.create_connection(("localhost", 80))


@pytest.mark.parametrize("relative", source_files())
def test_source_imports_only_local_capabilities(relative: str) -> None:
    tree = ast.parse((REPO_ROOT / relative).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        modules: list[str] = []
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules = [node.module]
        for module in modules:
            root = module.split(".")[0]
            assert root not in FORBIDDEN_MODULES, f"{relative} imports {module}"
            assert root == "ai_devmemory" or root in sys.stdlib_module_names, (
                f"{relative} imports the third-party module {module} (ADR-0002)"
            )
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in FORBIDDEN_CALLS, f"{relative} calls {node.func.id}()"
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            assert (node.value.id, node.attr) not in {("os", "system"), ("os", "popen")}, (
                f"{relative} uses os.{node.attr}"
            )


def test_the_scan_covers_the_whole_package() -> None:
    names = {name.replace("\\", "/") for name in source_files()}
    for expected in ("cli.py", "service.py", "repository.py", "exchange.py", "projects.py"):
        assert f"src/ai_devmemory/{expected}" in names
