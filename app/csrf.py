"""FR-22：管理页 CSRF token 的生成与校验。

登录前由 GET /admin/login 下发预会话 token（签名 Cookie + 表单隐藏域）；
登录后 token 绑定进签名会话。所有 /api/admin/* POST 统一挂 require_csrf，
缺失或校验失败一律 403，比较使用 hmac.compare_digest。
"""

import hmac
import secrets
from typing import Optional

from fastapi import HTTPException, Request, Response
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.auth import (
    SESSION_COOKIE_NAME,
    get_secret_key,
    is_secure_request,
    read_session,
)

CSRF_FIELD = "csrf_token"
CSRF_COOKIE_NAME = "whocare_csrf"
CSRF_HEADER = "X-CSRF-Token"
PRELOGIN_MAX_AGE = 15 * 60
_CSRF_SALT = "whocare-prelogin-csrf"


def generate_csrf_token() -> str:
    """FR-22：生成随机 CSRF token。"""
    return secrets.token_urlsafe(32)


def _prelogin_serializer() -> URLSafeTimedSerializer:
    """FR-22：预会话 token 用与会话不同的 salt 签名，避免互相冒充。"""
    return URLSafeTimedSerializer(get_secret_key(), salt=_CSRF_SALT)


def sign_csrf_token(token: str) -> str:
    """FR-22：签名预会话 CSRF token。"""
    return _prelogin_serializer().dumps({"token": token})


def read_csrf_cookie(cookie: Optional[str]) -> Optional[str]:
    """FR-22：验签预会话 token Cookie，超过 15 分钟视为失效。"""
    if not cookie:
        return None
    try:
        data = _prelogin_serializer().loads(cookie, max_age=PRELOGIN_MAX_AGE)
    except (BadSignature, SignatureExpired):
        return None
    if not isinstance(data, dict):
        return None
    token = data.get("token")
    return token if isinstance(token, str) else None


def issue_prelogin_csrf(response: Response, token: str, request: Request) -> None:
    """FR-22：随登录页下发预会话 CSRF Cookie，路径为 / 以便 /api/admin 接收。"""
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=sign_csrf_token(token),
        max_age=PRELOGIN_MAX_AGE,
        httponly=True,
        secure=is_secure_request(request),
        samesite="strict",
        path="/",
    )


async def require_csrf(request: Request) -> None:
    """FR-22：所有管理 POST 的 CSRF 依赖；缺 token 或不匹配返回 403。"""
    session = read_session(request.cookies.get(SESSION_COOKIE_NAME))
    if session is not None:
        expected = session.csrf_token
    else:
        expected = read_csrf_cookie(request.cookies.get(CSRF_COOKIE_NAME))

    form = await request.form()
    submitted = form.get(CSRF_FIELD) or request.headers.get(CSRF_HEADER, "")
    if not submitted or not expected or not hmac.compare_digest(str(submitted), str(expected)):
        raise HTTPException(status_code=403, detail="CSRF token missing or invalid")
