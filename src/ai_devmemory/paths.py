"""Data-home resolution and validation of every path derived from user input."""

from __future__ import annotations

import contextlib
import os
import re
import sys
from collections.abc import Mapping
from pathlib import Path

from ai_devmemory.errors import ValidationError

APP_DIR = "ai-devmemory"
DB_NAME = "memory.db"
ENV_HOME = "AI_DEVMEMORY_HOME"

_SLUG_RE = re.compile(r"[a-z0-9-]{1,64}")
_WINDOWS_RESERVED = frozenset(
    ["con", "prn", "aux", "nul"]
    + [f"com{i}" for i in range(1, 10)]
    + [f"lpt{i}" for i in range(1, 10)]
)
MAX_RELATIVE_PATH = 500


def validate_slug(slug: object) -> str:
    """A project slug becomes a directory name, so the rules are strict."""
    if not isinstance(slug, str) or not _SLUG_RE.fullmatch(slug):
        raise ValidationError(
            "project slug must be 1-64 characters from a-z, 0-9 and '-' (no spaces, dots, "
            "slashes or upper case)"
        )
    if slug in _WINDOWS_RESERVED:
        raise ValidationError(f"project slug {slug!r} is a reserved device name on Windows")
    return slug


def data_home(
    environ: Mapping[str, str] | None = None,
    platform: str | None = None,
    user_home: Path | None = None,
) -> Path:
    """Directory that holds all projects.

    ``AI_DEVMEMORY_HOME`` wins when set (must be absolute). Otherwise the conventional
    per-user data directory of the operating system is used.
    """
    env = os.environ if environ is None else environ
    system = sys.platform if platform is None else platform
    home = Path.home() if user_home is None else user_home

    override = env.get(ENV_HOME, "")
    if override:
        path = Path(override)
        if not path.is_absolute():
            raise ValidationError(f"{ENV_HOME} must be an absolute path")
        return path
    if system.startswith("win"):
        local = env.get("LOCALAPPDATA", "")
        base = Path(local) if local and Path(local).is_absolute() else home / "AppData" / "Local"
    elif system == "darwin":
        base = home / "Library" / "Application Support"
    else:
        xdg = env.get("XDG_DATA_HOME", "")
        base = Path(xdg) if xdg and Path(xdg).is_absolute() else home / ".local" / "share"
    return base / APP_DIR


def project_dir(home: Path, slug: str) -> Path:
    """Directory of one project. Refuses slugs and symlinks that leave the data home."""
    validate_slug(slug)
    projects_root = home / "projects"
    candidate = projects_root / slug
    resolved_root = projects_root.resolve()
    if resolved_root not in candidate.resolve().parents:
        raise ValidationError(f"project directory for {slug!r} escapes the data home")
    return candidate


def db_path(home: Path, slug: str) -> Path:
    """Database file of one project. A symbolic link in its place is never followed."""
    candidate = project_dir(home, slug) / DB_NAME
    if candidate.is_symlink():
        raise ValidationError(
            f"the database of project {slug!r} is a symbolic link; refusing to follow it"
        )
    return candidate


def move_into_place(temporary: Path, target: Path, *, overwrite: bool) -> None:
    """Move a finished file to its final name.

    Without ``overwrite`` the move fails with ``FileExistsError`` if the target appeared
    in the meantime, so two processes can never silently replace each other's file.
    """
    if overwrite:
        temporary.replace(target)
        return
    try:
        os.link(temporary, target)  # atomic "create only if absent" on all platforms
    except FileExistsError:
        raise
    except OSError:
        # File systems without hard links: claim the name with an exclusive create
        # (fails with FileExistsError if anyone else has it), then replace that
        # placeholder, which only this process owns, with the finished file.
        os.close(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
        try:
            temporary.replace(target)
        except BaseException:
            with contextlib.suppress(OSError):
                target.unlink()
            raise
        return
    temporary.unlink()


def validate_relative_path(path: object) -> str:
    """Validate a project-relative POSIX path (used for code anchors).

    Rejects absolute paths, drive letters, UNC paths, backslashes, ``.``/``..``
    segments, empty segments, control characters and reserved Windows device names.
    """
    if not isinstance(path, str) or not 1 <= len(path) <= MAX_RELATIVE_PATH:
        raise ValidationError(f"path must be 1-{MAX_RELATIVE_PATH} characters")
    if "\\" in path:
        raise ValidationError("path must use '/' separators")
    if path.startswith("/") or (len(path) >= 2 and path[1] == ":"):
        raise ValidationError("path must be relative to the project root")
    if any(ord(char) < 32 or ord(char) == 127 or 0xD800 <= ord(char) <= 0xDFFF for char in path):
        raise ValidationError("path contains a control character or invalid Unicode")
    for segment in path.split("/"):
        if segment in ("", ".", ".."):
            raise ValidationError("path must not contain empty, '.' or '..' segments")
        if segment.split(".")[0].lower() in _WINDOWS_RESERVED:
            raise ValidationError(f"path segment {segment!r} is a reserved device name")
        if segment.endswith((" ", ".")):
            raise ValidationError("path segments must not end with a space or dot")
    return path
