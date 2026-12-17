"""FR-23：内容路径白名单、slug 校验与管理写入路径边界。

本模块是路径安全的唯一来源：访客读取、图片路由与管理后台写入共用同一套校验。
对应 docs/03-模型设计说明书.md 第 3.5~3.7 节与 docs/04-编码规范.md 第 6.2 节。
"""

import re
from pathlib import Path
from typing import Iterable, Optional

COURSE_SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
CHAPTER_SLUG_RE = re.compile(r"^\d{2}-[a-z0-9]+(-[a-z0-9]+)*$")
LESSON_SLUG_RE = re.compile(r"^\d{2}-[a-z0-9]+(-[a-z0-9]+)*\.md$")

MAX_LESSON_BYTES = 200_000
MAX_JSON_BYTES = 65_536
MAX_REQUEST_BYTES = 262_144

_WRITE_KINDS = {
    "course": ("courses.json", False, False, False),
    "chapter": ("chapter.json", True, True, False),
    "lesson": ("lesson", True, True, True),
    "course_delete": ("course.deleted", True, False, False),
    "chapter_delete": ("chapter.deleted", True, True, False),
    "lesson_delete": ("lesson.deleted", True, True, True),
}


class UnsafePathError(ValueError):
    """FR-23：写入路径未通过白名单或越出 content-local/ 边界。"""


def is_valid_course_slug(value: str) -> bool:
    """FR-23：校验课程 code 是否为 ASCII slug。"""
    return bool(COURSE_SLUG_RE.fullmatch(value))


def is_valid_chapter_slug(value: str) -> bool:
    """FR-23：校验章节目录名是否为“数字前缀-ASCII slug”。"""
    return bool(CHAPTER_SLUG_RE.fullmatch(value))


def is_valid_lesson_slug(value: str) -> bool:
    """FR-23：校验知识点文件名是否为“数字前缀-ASCII slug.md”。"""
    return bool(LESSON_SLUG_RE.fullmatch(value))


def is_safe_relative_parts(course: str, chapter: str, lesson: str) -> bool:
    """FR-23：三段路径组合前必须全部通过 slug 白名单。"""
    return (
        is_valid_course_slug(course)
        and is_valid_chapter_slug(chapter)
        and is_valid_lesson_slug(lesson)
    )


def _is_safe_part(part: str) -> bool:
    """拒绝路径分隔符、相对段、NUL 与绝对路径段。"""
    return (
        bool(part)
        and part not in (".", "..")
        and "\\" not in part
        and "\x00" not in part
        and not Path(part).is_absolute()
    )


def safe_path(root: Path, parts: Iterable[str]) -> Optional[Path]:
    """FR-23：组合后必须仍在 root 内，且路径链上无符号链接。"""
    segments = [str(part) for part in parts]
    if not segments or any(not _is_safe_part(part) for part in segments):
        return None

    candidate = root.joinpath(*segments)
    current = root
    for part in segments:
        current = current / part
        if current.is_symlink():
            return None
    try:
        resolved = candidate.resolve()
        root_resolved = root.resolve()
    except OSError:
        return None
    if root_resolved != resolved and root_resolved not in resolved.parents:
        return None
    return candidate


def validate_write_target(
    local_root: Path,
    kind: str,
    course: str,
    chapter: Optional[str] = None,
    lesson: Optional[str] = None,
) -> Path:
    """FR-23：把管理写入目标解析为 content-local/ 内的合法绝对路径。

    kind 取 course/chapter/lesson 及对应 *_delete；任一参数不合法即抛 UnsafePathError。
    调用方（I3 的保存与隐藏接口）必须走此函数，不得自行拼路径。
    """
    if kind not in _WRITE_KINDS:
        raise UnsafePathError(f"未知的写入类型: {kind}")

    suffix, need_course, need_chapter, need_lesson = _WRITE_KINDS[kind]
    if need_course and not is_valid_course_slug(course):
        raise UnsafePathError(f"非法课程 code: {course!r}")
    if need_chapter and (chapter is None or not is_valid_chapter_slug(chapter)):
        raise UnsafePathError(f"非法章节目录名: {chapter!r}")
    if need_lesson and (lesson is None or not is_valid_lesson_slug(lesson)):
        raise UnsafePathError(f"非法知识点文件名: {lesson!r}")

    if suffix == "courses.json":
        parts = ["courses.json"]
    elif suffix == "course.deleted":
        parts = [f"{course}.deleted"]
    elif suffix == "chapter.deleted":
        parts = [course, f"{chapter}.deleted"]
    elif suffix == "chapter.json":
        parts = [course, chapter, "chapter.json"]
    elif suffix == "lesson.deleted":
        parts = [course, chapter, f"{lesson}.deleted"]
    else:
        parts = [course, chapter, lesson]

    path = safe_path(local_root, parts)
    if path is None:
        raise UnsafePathError(f"写入路径越界或含符号链接: {kind} {course} {chapter} {lesson}")
    return path
