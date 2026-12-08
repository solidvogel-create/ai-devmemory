"""Exception hierarchy. Each error class maps to a documented CLI exit code."""

from __future__ import annotations


class DevMemoryError(Exception):
    """Base class for all expected, user-facing errors."""

    exit_code = 1


class ValidationError(DevMemoryError):
    """Input was rejected (wrong type, size, format or vocabulary)."""

    exit_code = 3


class NotFoundError(DevMemoryError):
    """The requested project or entry does not exist."""

    exit_code = 4


class ConflictError(DevMemoryError):
    """The operation would overwrite something or hit a concurrent change."""

    exit_code = 5


class StorageError(DevMemoryError):
    """The database is unusable, locked, corrupt or from a newer version."""

    exit_code = 6
