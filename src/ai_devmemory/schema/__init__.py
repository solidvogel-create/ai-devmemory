"""Versioned SQL schema files shipped with the package."""

from __future__ import annotations

from importlib.resources import files

DRAFT_SCHEMA = "v1_draft.sql"


def load_schema(name: str = DRAFT_SCHEMA) -> str:
    """Return the SQL text of a bundled schema file.

    Only names of files shipped in this package are accepted; no path components.
    """
    if "/" in name or "\\" in name or not name.endswith(".sql"):
        raise ValueError(f"invalid schema name: {name!r}")
    return files(__package__).joinpath(name).read_text(encoding="utf-8")
