"""FR-23 路径白名单与内容模型单元测试。"""

from pathlib import Path

import pytest

from app.content import (
    Chapter,
    ContentStore,
    Course,
    Lesson,
    is_safe_relative_parts,
    is_valid_chapter_slug,
    is_valid_course_slug,
    is_valid_lesson_slug,
)


@pytest.mark.parametrize(
    "value",
    ["linux", "python-ops", "a1", "k8s-ops"],
)
def test_is_valid_course_slug_accepts_ascii_slug(value: str) -> None:
    assert is_valid_course_slug(value) is True


@pytest.mark.parametrize(
    "value",
    ["Linux", "../linux", "linux ops", "linux_", "", "linux/01-setup"],
)
def test_is_valid_course_slug_rejects_unsafe_value(value: str) -> None:
    assert is_valid_course_slug(value) is False


@pytest.mark.parametrize(
    "value",
    ["01-setup", "03-permissions", "02-basic-commands"],
)
def test_is_valid_chapter_slug_accepts_numeric_prefix(value: str) -> None:
    assert is_valid_chapter_slug(value) is True


@pytest.mark.parametrize(
    "value",
    ["setup", "01-环境准备", "../01-setup", "1-setup"],
)
def test_is_valid_chapter_slug_rejects_unsafe_value(value: str) -> None:
    assert is_valid_chapter_slug(value) is False


@pytest.mark.parametrize(
    "value",
    ["01-why-linux.md", "02-chmod-and-chown.md"],
)
def test_is_valid_lesson_slug_accepts_numeric_prefix(value: str) -> None:
    assert is_valid_lesson_slug(value) is True


@pytest.mark.parametrize(
    "value",
    ["why-linux.md", "01-为什么学.md", "../01-x.md", "01-x.txt"],
)
def test_is_valid_lesson_slug_rejects_unsafe_value(value: str) -> None:
    assert is_valid_lesson_slug(value) is False


def test_is_safe_relative_parts_accepts_valid_triple() -> None:
    assert is_safe_relative_parts("linux", "01-setup", "01-why-linux.md") is True


def test_is_safe_relative_parts_rejects_traversal_in_lesson() -> None:
    assert is_safe_relative_parts("linux", "01-setup", "../../etc/passwd") is False


def test_content_dataclasses_build_navigation_relationship() -> None:
    lesson = Lesson(
        slug="01-why-linux.md",
        title="为什么要学 Linux",
        order=1,
        course_code="linux",
        chapter_slug="01-setup",
    )
    chapter = Chapter(
        slug="01-setup",
        name="环境准备",
        order=1,
        course_code="linux",
        lessons=[lesson],
    )
    course = Course(
        code="linux",
        name="Linux 运维基础",
        order=1,
        chapters=[chapter],
    )

    assert course.chapters[0].lessons[0].title == "为什么要学 Linux"
    assert lesson.source == "upstream"
    assert lesson.hidden is False


def test_content_store_uses_injected_roots(tmp_path: Path) -> None:
    upstream = tmp_path / "content"
    local = tmp_path / "content-local"
    store = ContentStore(upstream, local)

    assert store.upstream_root == upstream
    assert store.local_root == local


@pytest.mark.skip(reason="FR-16/FR-17 未实现：待 ContentStore.build_index 完成后启用")
def test_build_index_merges_upstream_and_local() -> None:
    raise NotImplementedError
