"""FR-23：路径白名单、resolve() 边界与管理写入目标单元测试。"""

from pathlib import Path

import pytest

from app.pathutil import (
    MAX_JSON_BYTES,
    MAX_LESSON_BYTES,
    MAX_REQUEST_BYTES,
    UnsafePathError,
    is_valid_course_slug,
    safe_path,
    validate_write_target,
)


def test_validate_write_target_accepts_all_legal_kinds(tmp_path: Path) -> None:
    expected = {
        "course": tmp_path / "courses.json",
        "chapter": tmp_path / "linux" / "01-setup" / "chapter.json",
        "lesson": tmp_path / "linux" / "01-setup" / "01-why-linux.md",
        "course_delete": tmp_path / "linux.deleted",
        "chapter_delete": tmp_path / "linux" / "01-setup.deleted",
        "lesson_delete": tmp_path / "linux" / "01-setup" / "01-why-linux.md.deleted",
    }
    for kind, target in expected.items():
        assert validate_write_target(
            tmp_path, kind, "linux", "01-setup", "01-why-linux.md"
        ) == target


@pytest.mark.parametrize(
    ("kind", "course", "chapter", "lesson"),
    [
        ("lesson", "../linux", "01-setup", "01-x.md"),
        ("lesson", "linux", "../01-setup", "01-x.md"),
        ("lesson", "linux", "01-setup", "../../01-x.md"),
        ("lesson", "/linux", "01-setup", "01-x.md"),
        ("lesson", "linux", "01-setup", "01-x.txt"),
        ("lesson", "Linux", "01-setup", "01-x.md"),
        ("chapter", "linux", "setup", None),
        ("unknown", "linux", "01-setup", "01-x.md"),
    ],
)
def test_validate_write_target_rejects_unsafe_input(
    tmp_path: Path, kind: str, course: str, chapter: str, lesson: str
) -> None:
    with pytest.raises(UnsafePathError):
        validate_write_target(tmp_path, kind, course, chapter, lesson)


def test_safe_path_rejects_relative_segments(tmp_path: Path) -> None:
    assert safe_path(tmp_path, ["..", "outside"]) is None
    assert safe_path(tmp_path, [".", "linux"]) is None
    assert safe_path(tmp_path, ["linux\\01-setup"]) is None
    assert safe_path(tmp_path, ["linux\x00"]) is None
    assert safe_path(tmp_path, []) is None


def test_safe_path_rejects_symlink_in_chain(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    original = Path.is_symlink

    def fake_is_symlink(path: Path) -> bool:
        return path.name == "linux" or original(path)

    monkeypatch.setattr(Path, "is_symlink", fake_is_symlink)
    assert safe_path(tmp_path, ["linux", "01-setup"]) is None
    assert is_valid_course_slug("linux") is True


def test_size_limits_match_design_document() -> None:
    assert MAX_LESSON_BYTES == 200_000
    assert MAX_JSON_BYTES == 65_536
    assert MAX_REQUEST_BYTES == 262_144
