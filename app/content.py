"""内容模型与文件扫描骨架，对应 FR-01~FR-17 与模型设计说明书第 2、3 节。"""

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

COURSE_SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
CHAPTER_SLUG_RE = re.compile(r"^\d{2}-[a-z0-9]+(-[a-z0-9]+)*$")
LESSON_SLUG_RE = re.compile(r"^\d{2}-[a-z0-9]+(-[a-z0-9]+)*\.md$")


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


@dataclass
class Course:
    code: str
    name: str
    order: int
    desc: str = ""
    source: str = "upstream"
    hidden: bool = False
    chapters: list["Chapter"] = field(default_factory=list)


@dataclass
class Chapter:
    slug: str
    name: str
    order: int
    course_code: str
    source: str = "upstream"
    hidden: bool = False
    lessons: list["Lesson"] = field(default_factory=list)


@dataclass
class Lesson:
    slug: str
    title: str
    order: int
    course_code: str
    chapter_slug: str
    summary: str = ""
    tags: list[str] = field(default_factory=list)
    updated: str = ""
    draft: bool = False
    markdown: str = ""
    html: str = ""
    source: str = "upstream"
    hidden: bool = False


class ContentStore:
    """负责两层目录合并、索引构建、内容解析与保存。"""

    def __init__(self, upstream_root: Path, local_root: Path) -> None:
        self.upstream_root = upstream_root
        self.local_root = local_root

    def build_index(self) -> list[Course]:
        """FR-16/FR-17：扫描 content/ 与 content-local/ 并构建导航树。"""
        raise NotImplementedError("TODO: 按 docs/03-模型设计说明书.md 第 6.1 节实现")

    def resolve(self, course: str, chapter: str, slug: str) -> Optional[Lesson]:
        """FR-05：按本地优先、隐藏标记优先的规则解析知识点。"""
        raise NotImplementedError("TODO: 按 docs/03-模型设计说明书.md 第 3.7 节实现")

    def save_lesson(self, course: str, chapter: str, slug: str, markdown: str) -> None:
        """FR-13：保存知识点到 content-local/。"""
        raise NotImplementedError("TODO: 先做路径与字段校验，再写文件")

    def hide(self, relative_path: str) -> None:
        """FR-14：写 .deleted 标记，不删除上游文件。"""
        raise NotImplementedError("TODO: 写 content-local/<target>.deleted")
