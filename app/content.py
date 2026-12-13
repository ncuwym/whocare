"""内容模型与文件扫描骨架，对应 FR-01~FR-17 与模型设计说明书第 2、3 节。"""

from dataclasses import dataclass, field
from pathlib import Path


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

    def resolve(self, course: str, chapter: str, slug: str) -> Lesson | None:
        """FR-05：按本地优先、隐藏标记优先的规则解析知识点。"""
        raise NotImplementedError("TODO: 按 docs/03-模型设计说明书.md 第 3.7 节实现")

    def save_lesson(self, course: str, chapter: str, slug: str, markdown: str) -> None:
        """FR-13：保存知识点到 content-local/。"""
        raise NotImplementedError("TODO: 先做路径与字段校验，再写文件")

    def hide(self, relative_path: str) -> None:
        """FR-14：写 .deleted 标记，不删除上游文件。"""
        raise NotImplementedError("TODO: 写 content-local/<target>.deleted")
