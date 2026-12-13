"""内容模型、双通道索引、Markdown 渲染与安全路径解析。

对应 FR-01~FR-17、FR-23、FR-24，以及 docs/03-模型设计说明书.md 第 3.5~3.7、6.1 节。
"""

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import bleach
import mistune
from mistune.toc import add_toc_hook, render_toc_ul

COURSE_SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
CHAPTER_SLUG_RE = re.compile(r"^\d{2}-[a-z0-9]+(-[a-z0-9]+)*$")
LESSON_SLUG_RE = re.compile(r"^\d{2}-[a-z0-9]+(-[a-z0-9]+)*\.md$")

_ALLOWED_TAGS = [
    "h1", "h2", "h3", "h4", "h5", "h6", "p", "br", "hr",
    "ul", "ol", "li", "blockquote", "pre", "code",
    "strong", "em", "del", "a", "img",
    "table", "thead", "tbody", "tr", "th", "td",
    "sup", "sub", "input",
]
_ALLOWED_ATTRIBUTES = {
    "*": ["id", "class"],
    "a": ["href", "title"],
    "img": ["src", "alt", "title"],
    "input": ["type", "checked", "disabled"],
}
_ALLOWED_PROTOCOLS = ["http", "https", "mailto"]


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


def _parse_frontmatter_scalar(raw: str) -> Any:
    """解析项目实际使用的简单 frontmatter 标量，避免依赖 Python 3.10+ 的库。"""
    value = raw.strip()
    if not value:
        return ""
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return []
        return [_parse_frontmatter_scalar(item) for item in inner.split(",")]
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1]
    lowered = value.lower()
    if lowered in ("true", "false"):
        return lowered == "true"
    if re.fullmatch(r"-?\d+", value):
        return int(value)
    return value


def parse_frontmatter(text: str) -> Tuple[Dict[str, Any], str]:
    """从 Markdown 中拆出 frontmatter 与正文；无 frontmatter 时原样返回正文。"""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text

    meta: Dict[str, Any] = {}
    for index in range(1, len(lines)):
        line = lines[index]
        if line.strip() == "---":
            for header_line in lines[1:index]:
                if ":" not in header_line or header_line.lstrip().startswith("#"):
                    continue
                key, raw_value = header_line.split(":", 1)
                key = key.strip()
                if key:
                    meta[key] = _parse_frontmatter_scalar(raw_value)
            body = "\n".join(lines[index + 1:]).lstrip("\n")
            return meta, body
    return {}, text


def _to_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _order_from_slug(slug: str) -> int:
    match = re.match(r"^(\d{2})", slug)
    return int(match.group(1)) if match else 0


class MarkdownRenderer:
    """FR-05/FR-24：mistune 渲染、bleach 消毒并生成 TOC。"""

    def __init__(self) -> None:
        self._markdown = mistune.create_markdown(
            escape=True,
            plugins=[
                "mistune.plugins.table.table",
                "mistune.plugins.formatting.strikethrough",
            ],
        )
        add_toc_hook(self._markdown, min_level=2, max_level=3)

    def render(self, markdown: str) -> Tuple[str, str]:
        html, state = self._markdown.parse(markdown or "")
        clean_html = bleach.clean(
            html,
            tags=_ALLOWED_TAGS,
            attributes=_ALLOWED_ATTRIBUTES,
            protocols=_ALLOWED_PROTOCOLS,
            strip=True,
            strip_comments=True,
        )
        toc_html = bleach.clean(
            render_toc_ul(state.env.get("toc_items", [])),
            tags=["ul", "li", "a"],
            attributes={"a": ["href"]},
            protocols=_ALLOWED_PROTOCOLS,
            strip=True,
            strip_comments=True,
        )
        return clean_html, toc_html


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
    toc_html: str = ""

    @property
    def link_slug(self) -> str:
        """路由使用不带 .md 的 slug，别名与文件内容保持一致。"""
        return self.slug[:-3] if self.slug.endswith(".md") else self.slug


class ContentStore:
    """负责两层目录合并、索引构建、内容解析与安全路径约束。"""

    def __init__(self, upstream_root: Path, local_root: Path) -> None:
        self.upstream_root = upstream_root
        self.local_root = local_root
        self.renderer = MarkdownRenderer()

    def build_index(self) -> list[Course]:
        """FR-16/FR-17：扫描 content/ 与 content-local/ 并构建可见三级导航树。"""
        courses = self._merge_courses()
        for course in courses:
            course.chapters = self._build_chapters(course.code)
        return courses

    def reload(self) -> list[Course]:
        """FR-17：供 /api/reload 与管理写操作重建索引。"""
        return self.build_index()

    def resolve(self, course: str, chapter: str, slug: str) -> Optional[Lesson]:
        """FR-05/FR-07：本地优先、隐藏标记优先；草稿与隐藏内容返回 None。"""
        if not is_valid_course_slug(course) or not is_valid_chapter_slug(chapter):
            return None
        if not slug.endswith(".md"):
            slug = slug + ".md"
        if not is_valid_lesson_slug(slug):
            return None
        if self._is_hidden(course, chapter, slug):
            return None

        path, source = self._select_lesson_path(course, chapter, slug)
        if path is None:
            return None
        lesson = self._read_lesson(path, course, chapter, slug, source)
        if lesson is None or lesson.draft:
            return None
        return lesson

    @staticmethod
    def _read_json(path: Optional[Path]) -> Any:
        if path is None or path.is_symlink() or not path.is_file():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            return None
        return data if isinstance(data, (dict, list)) else None

    def _safe_path(self, root: Path, parts: Iterable[str]) -> Optional[Path]:
        """FR-23：组合后必须仍在 root 内，且不接受符号链接。"""
        candidate = root.joinpath(*parts)
        if candidate.is_symlink():
            return None
        try:
            resolved = candidate.resolve()
            root_resolved = root.resolve()
        except OSError:
            return None
        if root_resolved != resolved and root_resolved not in resolved.parents:
            return None
        return candidate

    def _read_json_from(self, root: Path, parts: Iterable[str]) -> Any:
        return self._read_json(self._safe_path(root, parts))

    def _marker_exists(self, *parts: str) -> bool:
        path = self._safe_path(self.local_root, parts)
        return path is not None and path.exists()

    def _is_hidden(self, course: str, chapter: Optional[str] = None, slug: Optional[str] = None) -> bool:
        if self._marker_exists(f"{course}.deleted"):
            return True
        if chapter is not None and self._marker_exists(course, f"{chapter}.deleted"):
            return True
        if slug is not None and self._marker_exists(course, chapter or "", f"{slug}.deleted"):
            return True
        return False

    def _load_courses(self, root: Path) -> Dict[str, Course]:
        data = self._read_json_from(root, ["courses.json"])
        if not isinstance(data, list):
            return {}
        courses: Dict[str, Course] = {}
        for raw in data:
            if not isinstance(raw, dict):
                continue
            code = str(raw.get("code", "")).strip()
            if not is_valid_course_slug(code):
                continue
            courses[code] = Course(
                code=code,
                name=str(raw.get("name") or code),
                order=_to_int(raw.get("order"), 999),
                desc=str(raw.get("desc") or ""),
            )
        return courses

    def _merge_courses(self) -> list[Course]:
        merged: Dict[str, Course] = {}
        for root, source in ((self.upstream_root, "upstream"), (self.local_root, "local")):
            for code, course in self._load_courses(root).items():
                if code in merged:
                    course.source = "local-overridden"
                else:
                    course.source = source
                merged[code] = course
        visible = [course for course in merged.values() if not self._is_hidden(course.code)]
        return sorted(visible, key=lambda course: (course.order, course.code))

    def _iter_chapter_slugs(self, root: Path, course: str) -> set[str]:
        base = self._safe_path(root, [course])
        if base is None or not base.is_dir():
            return set()
        try:
            return {
                item.name
                for item in base.iterdir()
                if not item.is_symlink()
                and item.is_dir()
                and is_valid_chapter_slug(item.name)
            }
        except OSError:
            return set()

    def _iter_lesson_slugs(self, root: Path, course: str, chapter: str) -> set[str]:
        base = self._safe_path(root, [course, chapter])
        if base is None or not base.is_dir():
            return set()
        try:
            return {
                item.name
                for item in base.iterdir()
                if not item.is_symlink()
                and item.is_file()
                and is_valid_lesson_slug(item.name)
            }
        except OSError:
            return set()

    def _select_lesson_path(self, course: str, chapter: str, slug: str) -> Tuple[Optional[Path], str]:
        local_path = self._safe_path(self.local_root, [course, chapter, slug])
        upstream_path = self._safe_path(self.upstream_root, [course, chapter, slug])
        local_exists = local_path is not None and local_path.is_file() and not local_path.is_symlink()
        upstream_exists = (
            upstream_path is not None and upstream_path.is_file() and not upstream_path.is_symlink()
        )
        if local_exists:
            return local_path, "local-overridden" if upstream_exists else "local"
        if upstream_exists:
            return upstream_path, "upstream"
        return None, ""

    def _merge_chapter_meta(self, course: str, chapter: str) -> Tuple[Dict[str, Any], str]:
        upstream_meta = self._read_json_from(
            self.upstream_root, [course, chapter, "chapter.json"]
        ) or {}
        local_meta = self._read_json_from(
            self.local_root, [course, chapter, "chapter.json"]
        ) or {}
        if not isinstance(upstream_meta, dict):
            upstream_meta = {}
        if not isinstance(local_meta, dict):
            local_meta = {}

        meta = dict(upstream_meta)
        meta.update(local_meta)
        upstream_present = bool(upstream_meta) or bool(
            self._iter_lesson_slugs(self.upstream_root, course, chapter)
        )
        local_present = bool(local_meta) or bool(
            self._iter_lesson_slugs(self.local_root, course, chapter)
        )
        if local_present and upstream_present:
            source = "local-overridden"
        elif local_present:
            source = "local"
        else:
            source = "upstream"
        return meta, source

    def _read_lesson(
        self,
        path: Path,
        course: str,
        chapter: str,
        slug: str,
        source: str,
    ) -> Optional[Lesson]:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return None
        meta, markdown = parse_frontmatter(text)
        html, toc_html = self.renderer.render(markdown)
        tags = meta.get("tags", [])
        if isinstance(tags, str):
            tags = [tags]
        if not isinstance(tags, list):
            tags = []
        return Lesson(
            slug=slug,
            title=str(meta.get("title") or slug[:-3]),
            order=_to_int(meta.get("order"), _order_from_slug(slug)),
            course_code=course,
            chapter_slug=chapter,
            summary=str(meta.get("summary") or ""),
            tags=[str(tag) for tag in tags],
            updated=str(meta.get("updated") or ""),
            draft=bool(meta.get("draft", False)),
            markdown=markdown,
            html=html,
            source=source,
            toc_html=toc_html,
        )

    def _build_chapters(self, course: str) -> list[Chapter]:
        slugs = self._iter_chapter_slugs(self.upstream_root, course)
        slugs.update(self._iter_chapter_slugs(self.local_root, course))
        chapters: list[Chapter] = []
        for slug in slugs:
            if self._is_hidden(course, slug):
                continue
            meta, source = self._merge_chapter_meta(course, slug)
            chapter = Chapter(
                slug=slug,
                name=str(meta.get("name") or slug),
                order=_to_int(meta.get("order"), _order_from_slug(slug)),
                course_code=course,
                source=source,
            )
            lesson_slugs = self._iter_lesson_slugs(self.upstream_root, course, slug)
            lesson_slugs.update(self._iter_lesson_slugs(self.local_root, course, slug))
            for lesson_slug in lesson_slugs:
                if self._is_hidden(course, slug, lesson_slug):
                    continue
                path, lesson_source = self._select_lesson_path(course, slug, lesson_slug)
                if path is None:
                    continue
                lesson = self._read_lesson(path, course, slug, lesson_slug, lesson_source)
                if lesson is None or lesson.draft:
                    continue
                chapter.lessons.append(lesson)
            chapter.lessons.sort(key=lambda lesson: (lesson.order, lesson.slug))
            chapters.append(chapter)
        return sorted(chapters, key=lambda chapter: (chapter.order, chapter.slug))
