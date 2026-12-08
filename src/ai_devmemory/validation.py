"""Input validation shared by the service layer and the importer.

Everything that reaches the database passes through these functions first. The
database repeats the most important limits as CHECK constraints (defence in depth).
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from datetime import UTC, datetime

from ai_devmemory import models
from ai_devmemory.errors import ValidationError

_ID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
_ID_PREFIX_RE = re.compile(r"[0-9a-f-]+")
_TAG_RE = re.compile(r"[a-z0-9_.-]+")
_TIMESTAMP_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")
TIMESTAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"

# Warn-only heuristics for credentials pasted into memory (threat T11).
_SECRET_PATTERNS: dict[str, re.Pattern[str]] = {
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"),
    "API key (sk-...)": re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    "AWS access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "GitHub fine-grained token": re.compile(r"\bgithub_pat_[A-Za-z0-9_]{22,}\b"),
    "Slack token": re.compile(r"\bxox[abeprs]-[A-Za-z0-9-]{10,}"),
    "Google API key": re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    "Stripe live key": re.compile(r"\b[sr]k_live_[A-Za-z0-9]{16,}\b"),
    "JSON Web Token": re.compile(
        r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"
    ),
    "password in a URL": re.compile(r"\b[a-z][a-z0-9+.-]*://[^/\s:@]+:[^/\s:@]{3,}@"),
}


def utc_now() -> str:
    """Current time as a UTC ISO-8601 string with second resolution."""
    return datetime.now(UTC).strftime(TIMESTAMP_FORMAT)


def clean_text(
    value: object,
    field: str,
    max_length: int,
    *,
    min_length: int = 0,
    multiline: bool = False,
) -> str:
    """Return ``value`` as validated text.

    Rejects non-strings, text that is not valid Unicode, NUL and other control
    characters (tabs and, for multiline fields, newlines are allowed) and text outside
    the length bounds. Windows line endings are normalised to ``\\n``.
    """
    if not isinstance(value, str):
        raise ValidationError(f"{field} must be text")
    text = value.replace("\r\n", "\n") if multiline else value
    # Length first: oversized input is refused before any per-character work.
    if len(text) > max_length:
        raise ValidationError(f"{field} is too long ({len(text)} > {max_length} characters)")
    if len(text) < min_length:
        raise ValidationError(f"{field} must not be empty")
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        raise ValidationError(f"{field} contains invalid Unicode") from None
    allowed = "\t\n" if multiline else ""
    for char in text:
        code = ord(char)
        if (code < 32 or code == 127) and char not in allowed:
            raise ValidationError(f"{field} contains a control character (U+{code:04X})")
    return text


def validate_kind(kind: object) -> str:
    if not isinstance(kind, str) or kind not in models.KINDS:
        raise ValidationError(f"unknown kind {kind!r}; expected one of: {', '.join(models.KINDS)}")
    return kind


def default_status(kind: str) -> str:
    return models.STATUSES_BY_KIND[kind][0]


def validate_status(kind: str, status: object) -> str:
    allowed = models.STATUSES_BY_KIND[kind]
    if not isinstance(status, str) or status not in allowed:
        raise ValidationError(
            f"status {status!r} is not valid for kind {kind!r}; expected one of: "
            f"{', '.join(allowed)}"
        )
    return status


def validate_priority(priority: object) -> int:
    if isinstance(priority, bool) or not isinstance(priority, int) or not 0 <= priority <= 3:
        raise ValidationError("priority must be an integer from 0 (critical) to 3 (low)")
    return priority


def validate_tags(tags: Iterable[object]) -> tuple[str, ...]:
    """Return the tags sorted and de-duplicated."""
    result: set[str] = set()
    for tag in tags:
        if (
            not isinstance(tag, str)
            or not 1 <= len(tag) <= models.MAX_TAG
            or not _TAG_RE.fullmatch(tag)
        ):
            raise ValidationError(
                f"invalid tag {tag!r}: use 1-{models.MAX_TAG} characters from a-z, 0-9, '_', "
                "'.', '-'"
            )
        result.add(tag)
    if len(result) > models.MAX_TAGS_PER_ENTRY:
        raise ValidationError(f"too many tags (max {models.MAX_TAGS_PER_ENTRY})")
    return tuple(sorted(result))


def validate_timestamp(value: object, field: str) -> str:
    if not isinstance(value, str) or not _TIMESTAMP_RE.fullmatch(value):
        raise ValidationError(f"{field} must be a UTC timestamp like 2026-01-31T12:00:00Z")
    try:
        datetime.strptime(value, TIMESTAMP_FORMAT)
    except ValueError:
        raise ValidationError(f"{field} is not a valid date/time") from None
    return value


def validate_optional_timestamp(value: object, field: str) -> str | None:
    return None if value is None else validate_timestamp(value, field)


def validate_id(value: object, field: str = "id") -> str:
    if not isinstance(value, str) or not _ID_RE.fullmatch(value):
        raise ValidationError(f"{field} must be a lowercase UUID")
    return value


def is_full_id(value: str) -> bool:
    return bool(_ID_RE.fullmatch(value))


def validate_id_prefix(value: object) -> str:
    if (
        not isinstance(value, str)
        or not models.MIN_ID_PREFIX <= len(value) <= 36
        or not _ID_PREFIX_RE.fullmatch(value)
    ):
        raise ValidationError(
            f"entry id must be a UUID or a prefix of at least {models.MIN_ID_PREFIX} characters"
        )
    return value


def secret_warnings(*texts: str) -> list[str]:
    """Names of credential patterns found in the texts (never the matched text itself)."""
    return [
        label
        for label, pattern in _SECRET_PATTERNS.items()
        if any(pattern.search(text) for text in texts)
    ]
