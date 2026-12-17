"""单管理员维护入口，对应 FR-10、FR-21、FR-22、FR-25。

路由分层：/admin 为页面，/api/admin 为接口；所有管理 POST 由 api_router
统一挂 CSRF 依赖，页面侧管理首页由 require_admin 保护。
"""

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import JSONResponse, Response

from app.audit import ACTION_LOGIN_FAILURE, ACTION_LOGIN_LOCKED, ACTION_LOGIN_SUCCESS
from app.auth import create_session, require_admin, set_session_cookie
from app.csrf import CSRF_COOKIE_NAME, generate_csrf_token, issue_prelogin_csrf, require_csrf
from app.password import verify_password

router = APIRouter(prefix="/admin", tags=["admin"])
api_router = APIRouter(
    prefix="/api/admin",
    tags=["admin"],
    dependencies=[Depends(require_csrf)],
)


def _client_ip(request: Request) -> str:
    """FR-25：取客户端 IP，取不到时记为 unknown。"""
    return request.client.host if request.client else "unknown"


@router.get("/login")
def login_page(request: Request) -> Response:
    """FR-10/FR-22：渲染登录页并下发预会话 CSRF token。"""
    token = generate_csrf_token()
    response = request.app.state.templates.TemplateResponse(
        request, "admin/login.html", {"csrf_token": token}
    )
    issue_prelogin_csrf(response, token, request)
    return response


@router.get("")
def admin_index(request: Request) -> Response:
    """FR-15/FR-21：管理首页需登录，并内嵌会话绑定的 CSRF token。"""
    session = require_admin(request)
    return request.app.state.templates.TemplateResponse(
        request, "admin/index.html", {"csrf_token": session.csrf_token}
    )


@api_router.post("/login")
def login(request: Request, password: str = Form(...)) -> JSONResponse:
    """FR-10：校验密码、失败锁定、下发会话 Cookie 并写审计日志。"""
    ip = _client_ip(request)
    guard = request.app.state.login_guard
    remaining = guard.remaining_lock_seconds(ip)
    if remaining:
        request.app.state.audit.append(ip, ACTION_LOGIN_LOCKED, "/api/admin/login")
        response = JSONResponse({"detail": "Too many failed attempts"}, status_code=429)
        response.headers["Retry-After"] = str(remaining)
        return response

    if not verify_password(password):
        guard.record_failure(ip)
        request.app.state.audit.append(ip, ACTION_LOGIN_FAILURE, "/api/admin/login")
        remaining = guard.remaining_lock_seconds(ip)
        status = 429 if remaining else 401
        response = JSONResponse({"detail": "Invalid password"}, status_code=status)
        if remaining:
            response.headers["Retry-After"] = str(remaining)
        return response

    guard.clear(ip)
    request.app.state.audit.append(ip, ACTION_LOGIN_SUCCESS, "/api/admin/login")
    session = create_session()
    response = JSONResponse({"status": "ok"})
    set_session_cookie(response, session, request)
    response.delete_cookie(CSRF_COOKIE_NAME, path="/")
    return response
