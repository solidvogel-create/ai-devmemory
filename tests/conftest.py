"""Shared fixtures. All test data is synthetic (see tests/README.md)."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from ai_devmemory.schema import load_schema

REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def db() -> Iterator[sqlite3.Connection]:
    """In-memory database with the draft schema applied."""
    connection = sqlite3.connect(":memory:")
    connection.executescript(load_schema())
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
    finally:
        connection.close()
