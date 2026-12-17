"""FR-23 路径白名单与内容模型单元测试。"""

from pathlib import Path

import pytest

from app.content import (
    Chapter,
    ContentStore,
    Course,
    Lesson,
    MarkdownRenderer,
    is_safe_relative_parts,
    sanitize_html,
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


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_build_index_merges_upstream_and_local(tmp_path: Path) -> None:
    upstream = tmp_path / "content"
    local = tmp_path / "content-local"

    _write(
        upstream / "courses.json",
        '[{"code":"linux","name":"Linux 上游","order":1,"desc":"upstream"},'
        '{"code":"docker","name":"Docker","order":2,"desc":"upstream"}]',
    )
    _write(
        local / "courses.json",
        '[{"code":"linux","name":"Linux 本地覆盖","order":1,"desc":"local"}]',
    )
    _write(
        upstream / "linux" / "01-setup" / "01-why-linux.md",
        "---\ntitle: 上游标题\norder: 1\n---\n\n上游正文\n",
    )
    _write(
        local / "linux" / "01-setup" / "01-why-linux.md",
        "---\ntitle: 本地标题\norder: 1\nupdated: 2026-12-14\n---\n\n本地正文\n",
    )
    _write(
        local / "linux" / "01-setup" / "02-local-only.md",
        "---\ntitle: 仅本地\norder: 2\n---\n\n本地新增\n",
    )
    _write(
        upstream / "linux" / "01-setup" / "03-hidden.md",
        "---\ntitle: 隐藏\norder: 3\n---\n\n隐藏正文\n",
    )
    _write(local / "linux" / "01-setup" / "03-hidden.md.deleted", "")
    _write(
        upstream / "linux" / "01-setup" / "04-draft.md",
        "---\ntitle: 草稿\norder: 4\ndraft: true\n---\n\n草稿正文\n",
    )
    _write(local / "docker.deleted", "")

    store = ContentStore(upstream, local)
    courses = store.build_index()

    assert [course.code for course in courses] == ["linux"]
    assert courses[0].name == "Linux 本地覆盖"
    assert courses[0].source == "local-overridden"
    lessons = courses[0].chapters[0].lessons
    assert [lesson.slug for lesson in lessons] == ["01-why-linux.md", "02-local-only.md"]
    assert lessons[0].title == "本地标题"
    assert lessons[0].source == "local-overridden"

    assert store.resolve("linux", "01-setup", "01-why-linux") is not None
    assert store.resolve("linux", "01-setup", "01-why-linux").title == "本地标题"
    assert store.resolve("linux", "01-setup", "03-hidden") is None
    assert store.resolve("linux", "01-setup", "04-draft") is None
    assert store.resolve("../linux", "01-setup", "01-why-linux") is None


def test_markdown_renderer_sanitizes_html_and_builds_toc() -> None:
    html, toc = MarkdownRenderer().render(
        "## 学习目标\n\n<script>alert('x')</script>\n\n| a | b |\n|---|---|\n| 1 | 2 |\n"
    )

    assert "<script" not in html
    assert 'id="toc_1"' in html
    assert 'href="#toc_1"' in toc
    assert "<table" in html


def test_sanitize_html_strips_event_handlers_and_unsafe_protocols() -> None:
    """FR-24：唯一消毒出口必须剔除脚本、事件属性与 javascript: 链接。"""
    clean = sanitize_html(
        '<p onclick="steal()">安全文本</p>'
        "<script>alert(1)</script>"
        '<a href="javascript:alert(1)">链接</a>'
    )

    assert "<script" not in clean
    assert "onclick" not in clean
    assert "javascript:" not in clean
    assert "安全文本" in clean
