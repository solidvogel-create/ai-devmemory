"""Input validation shared by the service and the importer."""

from __future__ import annotations

import re

import pytest

from ai_devmemory import models
from ai_devmemory import validation as v
from ai_devmemory.errors import ValidationError


def test_utc_now_has_the_documented_shape() -> None:
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", v.utc_now())
    assert v.validate_timestamp(v.utc_now(), "now")


def test_clean_text_accepts_unicode() -> None:
    text = "Grüße, 世界, 🚀, e\u0301, \u202eright-to-left"
    assert v.clean_text(text, "title", 200) == text


def test_clean_text_normalises_windows_line_endings() -> None:
    assert v.clean_text("a\r\nb\tc\n", "body", 100, multiline=True) == "a\nb\tc\n"


@pytest.mark.parametrize("value", [None, 5, b"bytes", ["list"], 1.5])
def test_clean_text_rejects_non_text(value: object) -> None:
    with pytest.raises(ValidationError, match="must be text"):
        v.clean_text(value, "title", 10)


@pytest.mark.parametrize("char", ["\x00", "\x01", "\x1b", "\x7f", "\n", "\r", "\t"])
def test_single_line_text_rejects_control_characters(char: str) -> None:
    with pytest.raises(ValidationError, match="control character"):
        v.clean_text(f"a{char}b", "title", 10)


@pytest.mark.parametrize("char", ["\x00", "\x08", "\x1b", "\x7f", "\r"])
def test_multiline_text_rejects_other_control_characters(char: str) -> None:
    with pytest.raises(ValidationError, match="control character"):
        v.clean_text(f"a{char}b", "body", 10, multiline=True)


def test_clean_text_rejects_lone_surrogates() -> None:
    with pytest.raises(ValidationError, match="invalid Unicode"):
        v.clean_text("a\ud800b", "title", 10)


def test_clean_text_length_bounds() -> None:
    assert v.clean_text("x" * 10, "title", 10, min_length=1) == "x" * 10
    with pytest.raises(ValidationError, match="too long"):
        v.clean_text("x" * 11, "title", 10)
    with pytest.raises(ValidationError, match="must not be empty"):
        v.clean_text("", "title", 10, min_length=1)


def test_every_kind_has_statuses_and_a_default() -> None:
    assert set(models.STATUSES_BY_KIND) == set(models.KINDS)
    for kind in models.KINDS:
        assert v.validate_kind(kind) == kind
        assert v.default_status(kind) == models.STATUSES_BY_KIND[kind][0]
        for status in models.STATUSES_BY_KIND[kind]:
            assert v.validate_status(kind, status) == status


@pytest.mark.parametrize("kind", ["instruction", "", "Decision", None, 3])
def test_unknown_kind_rejected(kind: object) -> None:
    with pytest.raises(ValidationError, match="unknown kind"):
        v.validate_kind(kind)


@pytest.mark.parametrize(
    ("kind", "status"),
    [("note", "open"), ("task", "accepted"), ("decision", "done"), ("bug", "blocked"), ("task", 1)],
)
def test_status_must_fit_the_kind(kind: str, status: object) -> None:
    with pytest.raises(ValidationError, match="not valid for kind"):
        v.validate_status(kind, status)


@pytest.mark.parametrize("priority", [-1, 4, True, "1", 1.0, None])
def test_invalid_priority_rejected(priority: object) -> None:
    with pytest.raises(ValidationError):
        v.validate_priority(priority)


def test_valid_priorities() -> None:
    assert [v.validate_priority(p) for p in range(4)] == [0, 1, 2, 3]


def test_tags_are_sorted_and_deduplicated() -> None:
    assert v.validate_tags(["zeta", "alpha", "zeta", "a.b_c-1"]) == ("a.b_c-1", "alpha", "zeta")


@pytest.mark.parametrize("tag", ["", "Upper", "has space", "x" * 51, "semi;colon", "ü", None, 1])
def test_invalid_tags_rejected(tag: object) -> None:
    with pytest.raises(ValidationError, match="invalid tag"):
        v.validate_tags([tag])


def test_too_many_tags_rejected() -> None:
    with pytest.raises(ValidationError, match="too many tags"):
        v.validate_tags([f"tag{i}" for i in range(models.MAX_TAGS_PER_ENTRY + 1)])


@pytest.mark.parametrize(
    "value",
    [
        "2026-02-30T00:00:00Z",
        "2026-13-01T00:00:00Z",
        "2026-01-31T25:00:00Z",
        "2026-01-31 12:00:00",
        "2026-01-31T12:00:00+01:00",
        "2026-01-31",
        "",
        None,
        20260131,
    ],
)
def test_invalid_timestamps_rejected(value: object) -> None:
    with pytest.raises(ValidationError):
        v.validate_timestamp(value, "review_after")


def test_optional_timestamp() -> None:
    assert v.validate_optional_timestamp(None, "x") is None
    assert v.validate_optional_timestamp("2026-01-31T12:00:00Z", "x") == "2026-01-31T12:00:00Z"


def test_ids() -> None:
    good = "0000002a-0000-4000-8000-000000000000"
    assert v.validate_id(good) == good
    assert v.is_full_id(good)
    assert not v.is_full_id(good[:8])
    for bad in [good.upper().replace("A", "A"), good[:-1], good + "0", "", None, 5]:
        if bad == good:
            continue
        with pytest.raises(ValidationError):
            v.validate_id(bad)


@pytest.mark.parametrize("prefix", ["0000002", "", "zzzzzzzz", "0000002a%", "0" * 37, None])
def test_invalid_id_prefix_rejected(prefix: object) -> None:
    with pytest.raises(ValidationError):
        v.validate_id_prefix(prefix)


def test_secret_warnings_name_the_pattern_but_never_the_secret() -> None:
    # Samples are assembled at runtime so that no credential-shaped text is committed.
    samples = {
        "private key": "-----BEGIN " + "RSA PRIVATE KEY-----",
        "GitHub token": "gh" + "p_" + "a" * 36,
        "API key (sk-...)": "s" + "k-" + "b" * 24,
        "AWS access key": "AK" + "IA" + "C" * 16,
        "GitHub fine-grained token": "github" + "_pat_" + "d" * 30,
        "Slack token": "xo" + "xb-" + "1234567890-abcdef",
        "Google API key": "AI" + "za" + "e" * 35,
        "Stripe live key": "sk" + "_live_" + "f" * 24,
        "JSON Web Token": ".".join(["ey" + "J" + "g" * 12, "ey" + "J" + "h" * 12, "i" * 12]),
        "password in a URL": "postgres://app:" + "s3cretvalue" + "@db.invalid/x",
    }
    for label, sample in samples.items():
        warnings = v.secret_warnings("harmless title", f"token: {sample}")
        assert warnings == [label]
        assert sample not in "".join(warnings)
    assert v.secret_warnings("Use SQLite", "Because it is local") == []
