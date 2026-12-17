"""FastAPI 入口：访客只读浏览路由与内容缓存入口。"""

from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.admin import api_router, router as admin_router
from app.audit import AuditLogger
from app.content import ContentStore, is_valid_chapter_slug, is_valid_course_slug
from app.login_guard import LoginGuard
from app.pathutil import safe_path

APP_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = APP_DIR.parent

app = FastAPI(title="whocare", version="0.1.0")
app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")
templates = Jinja2Templates(directory=APP_DIR / "templates")
app.state.templates = templates
app.include_router(admin_router)
app.include_router(api_router)
app.state.store = ContentStore(PROJECT_ROOT / "content", PROJECT_ROOT / "content-local")
app.state.audit = AuditLogger(PROJECT_ROOT / "data" / "admin.log")
app.state.login_guard = LoginGuard()


def _render(request: Request, template: str, **context):
    """统一注入导航树与当前分支高亮状态，供 FR-02 使用。"""
    context.setdefault("courses", request.app.state.store.build_index())
    context.setdefault("active_course", None)
    context.setdefault("active_chapter", None)
    context.setdefault("active_lesson", None)
    return templates.TemplateResponse(request, template, context)


def _find_course(courses, code):
    return next((course for course in courses if course.code == code), None)


def _find_chapter(course, slug):
    if course is None:
        return None
    return next((chapter for chapter in course.chapters if chapter.slug == slug), None)


def _recent_lessons(courses, limit: int = 5):
    lessons = [
        lesson
        for course in courses
        for chapter in course.chapters
        for lesson in chapter.lessons
        if lesson.updated
    ]
    return sorted(lessons, key=lambda lesson: (lesson.updated, lesson.slug), reverse=True)[:limit]


def _safe_image_path(root: Path, parts: list[str]) -> Optional[Path]:
    """FR-23/FR-06：复用统一路径白名单，与管理写入共用 resolve() 边界。"""
    candidate = safe_path(root, parts)
    return candidate if candidate is not None and candidate.is_file() else None


@app.get("/health")
def health() -> dict[str, str]:
    """FR-30：健康检查。"""
    return {"status": "ok"}


@app.post("/api/reload")
def reload_content(request: Request) -> dict[str, object]:
    """FR-17：重建导航树与 Markdown 缓存。"""
    courses = request.app.state.store.reload()
    lesson_count = sum(len(chapter.lessons) for course in courses for chapter in course.chapters)
    return {"status": "ok", "courses": len(courses), "lessons": lesson_count}


@app.get("/")
def index(request: Request):
    """FR-01：首页课程卡片与最近更新。"""
    courses = request.app.state.store.build_index()
    return _render(request, "index.html", courses=courses, recent=_recent_lessons(courses))


@app.get("/courses")
def courses_page(request: Request):
    """FR-01：课程列表的显式路径，内容复用首页。"""
    return index(request)


@app.get("/courses/{course}")
def course_page(request: Request, course: str):
    """FR-03：课程页列出章节及每章知识点。"""
    if not is_valid_course_slug(course):
        raise HTTPException(status_code=404, detail="Not Found")
    courses = request.app.state.store.build_index()
    node = _find_course(courses, course)
    if node is None:
        raise HTTPException(status_code=404, detail="Not Found")
    return _render(request, "course.html", course=node, active_course=course)


@app.get("/courses/{course}/{chapter}")
def chapter_page(request: Request, course: str, chapter: str):
    """FR-04：章节页列出该章节下所有知识点。"""
    if not is_valid_course_slug(course) or not is_valid_chapter_slug(chapter):
        raise HTTPException(status_code=404, detail="Not Found")
    courses = request.app.state.store.build_index()
    course_node = _find_course(courses, course)
    chapter_node = _find_chapter(course_node, chapter)
    if chapter_node is None:
        raise HTTPException(status_code=404, detail="Not Found")
    return _render(
        request,
        "chapter.html",
        course=course_node,
        chapter=chapter_node,
        active_course=course,
        active_chapter=chapter,
    )


@app.get("/learn/{course}/{chapter}/{slug}")
def lesson_page(request: Request, course: str, chapter: str, slug: str):
    """FR-05/FR-07：渲染知识点；隐藏、草稿或不存在均返回 404。"""
    lesson = request.app.state.store.resolve(course, chapter, slug)
    if lesson is None:
        raise HTTPException(status_code=404, detail="Not Found")
    courses = request.app.state.store.build_index()
    course_node = _find_course(courses, course)
    chapter_node = _find_chapter(course_node, chapter)
    return _render(
        request,
        "article.html",
        course=course_node,
        chapter=chapter_node,
        lesson=lesson,
        active_course=course,
        active_chapter=chapter,
        active_lesson=lesson.slug,
    )


@app.get("/content/images/{image_path:path}")
def content_image(request: Request, image_path: str):
    """FR-06：本地图片优先，Git 上游图片兜底；拒绝路径穿越。"""
    parts = image_path.split("/")
    store = request.app.state.store
    local_path = _safe_image_path(store.local_root / "images", parts)
    upstream_path = _safe_image_path(store.upstream_root / "images", parts)
    path = local_path or upstream_path
    if path is None:
        raise HTTPException(status_code=404, detail="Not Found")
    return FileResponse(path)
