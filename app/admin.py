"""单管理员维护入口骨架，对应 FR-10~FR-26。"""

from fastapi import APIRouter

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/login")
def login_page() -> dict[str, str]:
    """FR-10：登录页，后续改为返回模板。"""
    return {"message": "TODO(FR-10): 渲染管理登录页"}


@router.get("")
def admin_index() -> dict[str, str]:
    """FR-15：管理首页，显示三级目录树与内容来源。"""
    return {"message": "TODO(FR-15): 渲染管理首页"}
