"""Data-home resolution and path validation (threats T2/T3, AC-M1-01, AC-M1-05)."""

from __future__ import annotations

from pathlib import Path

import pytest

from ai_devmemory import paths
from ai_devmemory.errors import ValidationError


@pytest.mark.parametrize("slug", ["demo", "a", "demo-project-2", "0", "x" * 64])
def test_valid_slugs(slug: str) -> None:
    assert paths.validate_slug(slug) == slug


@pytest.mark.parametrize(
    "slug",
    [
        "",
        "Upper",
        "has space",
        "../escape",
        "..",
        ".",
        "a/b",
        "a\\b",
        "c:",
        "dot.name",
        "semi;colon",
        "x" * 65,
        "nul",
        "con",
        "com1",
        "lpt9",
        "tab\tname",
        "new\nline",
        "ümlaut",
        None,
        7,
    ],
)
def test_invalid_slugs_rejected(slug: object) -> None:
    with pytest.raises(ValidationError):
        paths.validate_slug(slug)


def test_data_home_prefers_absolute_override(tmp_path: Path) -> None:
    override = tmp_path / "custom"
    assert paths.data_home({"AI_DEVMEMORY_HOME": str(override)}) == override


def test_data_home_rejects_relative_override() -> None:
    with pytest.raises(ValidationError, match="absolute"):
        paths.data_home({"AI_DEVMEMORY_HOME": "relative/dir"})


def test_data_home_per_platform(tmp_path: Path) -> None:
    user = tmp_path / "user"
    local = tmp_path / "local"
    xdg = tmp_path / "xdg"
    assert paths.data_home({}, "win32", user) == user / "AppData" / "Local" / "ai-devmemory"
    assert paths.data_home({"LOCALAPPDATA": str(local)}, "win32", user) == local / "ai-devmemory"
    assert paths.data_home({"LOCALAPPDATA": "relative"}, "win32", user) == (
        user / "AppData" / "Local" / "ai-devmemory"
    )
    assert paths.data_home({}, "darwin", user) == (
        user / "Library" / "Application Support" / "ai-devmemory"
    )
    assert paths.data_home({}, "linux", user) == user / ".local" / "share" / "ai-devmemory"
    assert paths.data_home({"XDG_DATA_HOME": str(xdg)}, "linux", user) == xdg / "ai-devmemory"
    assert paths.data_home({"XDG_DATA_HOME": "relative"}, "linux", user) == (
        user / ".local" / "share" / "ai-devmemory"
    )


def test_data_home_default_uses_real_environment() -> None:
    assert paths.data_home().name == "ai-devmemory"


def test_db_path_layout(home: Path) -> None:
    assert paths.db_path(home, "demo") == home / "projects" / "demo" / "memory.db"


def test_project_dir_rejects_traversal(home: Path) -> None:
    for slug in ["..", "../..", "a/../../b"]:
        with pytest.raises(ValidationError):
            paths.project_dir(home, slug)


def test_project_dir_rejects_symlink_out_of_data_home(home: Path, tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (home / "projects").mkdir(parents=True)
    link = home / "projects" / "evil"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("symbolic links are not available for this user")
    with pytest.raises(ValidationError, match="escapes"):
        paths.project_dir(home, "evil")


def test_move_into_place(tmp_path: Path) -> None:
    target = tmp_path / "final.txt"
    first = tmp_path / "first.tmp"
    first.write_text("first", encoding="utf-8")
    paths.move_into_place(first, target, overwrite=False)
    assert (target.read_text(encoding="utf-8"), first.exists()) == ("first", False)

    second = tmp_path / "second.tmp"
    second.write_text("second", encoding="utf-8")
    with pytest.raises(FileExistsError):
        paths.move_into_place(second, target, overwrite=False)
    assert target.read_text(encoding="utf-8") == "first"
    paths.move_into_place(second, target, overwrite=True)
    assert (target.read_text(encoding="utf-8"), second.exists()) == ("second", False)


def test_move_into_place_without_hard_links(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unsupported(*args: object, **kwargs: object) -> None:
        raise OSError("hard links are not supported here (simulated)")

    monkeypatch.setattr("os.link", unsupported)
    target = tmp_path / "final.txt"
    first = tmp_path / "first.tmp"
    first.write_text("first", encoding="utf-8")
    paths.move_into_place(first, target, overwrite=False)
    assert target.read_text(encoding="utf-8") == "first"
    second = tmp_path / "second.tmp"
    second.write_text("second", encoding="utf-8")
    with pytest.raises(FileExistsError):
        paths.move_into_place(second, target, overwrite=False)
    assert target.read_text(encoding="utf-8") == "first"


@pytest.mark.parametrize(
    "path", ["src/demo/module.py", "README.md", "notes/file..txt", "a..b/c", "..hidden", ".env"]
)
def test_valid_relative_paths(path: str) -> None:
    assert paths.validate_relative_path(path) == path


@pytest.mark.parametrize(
    "path",
    [
        "",
        "/etc/passwd",
        "../secret.txt",
        "src/../../x",
        "src/..",
        "..",
        ".",
        "./x",
        "a//b",
        "a/",
        "C:/Windows/x",
        "c:x",
        "src\\win.py",
        "\\\\server\\share",
        "nul",
        "dir/CON.txt",
        "dir/name.",
        "dir/name ",
        "a\x00b",
        "a\nb",
        "lone\ud800surrogate",
        "x" * 501,
        None,
        b"bytes",
    ],
)
def test_invalid_relative_paths_rejected(path: object) -> None:
    with pytest.raises(ValidationError):
        paths.validate_relative_path(path)
