"""FastAPI 入口：先搭可运行骨架，业务实现按 FR 编号逐步补齐。"""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.admin import router as admin_router

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(title="whocare", version="0.1.0")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")
app.include_router(admin_router)


@app.get("/health")
def health() -> dict[str, str]:
    """FR-30：健康检查。"""
    return {"status": "ok"}


@app.post("/api/reload")
def reload_content() -> dict[str, str]:
    """FR-17：刷新内容缓存。当前为骨架，待 ContentStore 接入。"""
    return {"status": "ok", "message": "reload TODO"}


@app.get("/")
def index(request: Request):
    """FR-01：首页。当前为占位数据，待 ContentStore 实现后接入。"""
    return templates.TemplateResponse(
        "index.html",
        {"request": request, "courses": [], "recent": []},
    )


# TODO(FR-02~FR-07): /courses、/courses/{course}、/courses/{course}/{chapter}、
#                    /learn/{course}/{chapter}/{slug}、/content/{path}
# TODO(FR-10~FR-26): 管理 API 路由与鉴权，见 app/admin.py
