"""Versioned SQL schema files shipped with the package.

``MIGRATIONS`` lists every schema step in order. A released file is never edited; a
schema change adds a new ``(version, file)`` pair.
"""

from __future__ import annotations

from importlib.resources import files

MIGRATIONS: tuple[tuple[int, str], ...] = ((1, "v1.sql"),)
SCHEMA_VERSION = MIGRATIONS[-1][0]
FTS_SCHEMA = "v1_fts.sql"


def load_schema(name: str = MIGRATIONS[0][1]) -> str:
    """Return the SQL text of a bundled schema file.

    Only names of files shipped in this package are accepted; no path components.
    """
    if "/" in name or "\\" in name or not name.endswith(".sql"):
        raise ValueError(f"invalid schema name: {name!r}")
    return files(__package__).joinpath(name).read_text(encoding="utf-8")
