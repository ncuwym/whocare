"""FR-10/FR-21：单管理员会话与签名 Cookie。

会话状态全部放在 itsdangerous 签名的 Cookie 中，不引入服务端会话表；
max_age 同时承担签名时效校验，实现 8 小时过期。
"""

import os
import secrets
from dataclasses import dataclass
from typing import Optional

from fastapi import HTTPException, Request, Response
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

SESSION_COOKIE_NAME = "whocare_admin"
SESSION_MAX_AGE = 8 * 3600
SECRET_KEY_ENV = "WHOCARE_SECRET_KEY"
_DEV_SECRET_FALLBACK = "whocare-local-dev-secret-change-me"
_SESSION_SALT = "whocare-admin-session"


@dataclass
class AdminSession:
    """FR-10：一次已签名会话，携带绑定 CSRF token。"""

    token: str
    csrf_token: str


def get_secret_key() -> str:
    """FR-10：签名密钥来自环境变量，本地开发使用兜底值。"""
    return os.getenv(SECRET_KEY_ENV, _DEV_SECRET_FALLBACK)


def get_serializer() -> URLSafeTimedSerializer:
    """FR-10：构造会话签名器。"""
    return URLSafeTimedSerializer(get_secret_key(), salt=_SESSION_SALT)


def create_session() -> AdminSession:
    """FR-10：生成随机 32 字节会话 token 与每会话 CSRF token。"""
    return AdminSession(token=secrets.token_urlsafe(32), csrf_token=secrets.token_urlsafe(32))


def sign_session(session: AdminSession) -> str:
    """FR-10：把会话字段序列化并签名。"""
    return get_serializer().dumps(
        {"token": session.token, "csrf_token": session.csrf_token}
    )


def read_session(cookie: Optional[str]) -> Optional[AdminSession]:
    """FR-10/FR-21：验签并解析会话；缺失、篡改或超过 8 小时均返回 None。"""
    if not cookie:
        return None
    try:
        data = get_serializer().loads(cookie, max_age=SESSION_MAX_AGE)
    except (BadSignature, SignatureExpired):
        return None
    if not isinstance(data, dict):
        return None
    token = data.get("token")
    csrf_token = data.get("csrf_token")
    if not isinstance(token, str) or not isinstance(csrf_token, str):
        return None
    return AdminSession(token=token, csrf_token=csrf_token)


def is_secure_request(request: Request) -> bool:
    """FR-26/FR-10：Caddy 终止 TLS 后以 X-Forwarded-Proto 判定请求是否 HTTPS。"""
    forwarded = request.headers.get("x-forwarded-proto", "")
    if forwarded:
        return forwarded.split(",")[0].strip().lower() == "https"
    return request.url.scheme == "https"


def set_session_cookie(response: Response, session: AdminSession, request: Request) -> None:
    """FR-10/FR-21：下发 HttpOnly + Secure(HTTPS) + SameSite=Strict 的 8 小时会话 Cookie。"""
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=sign_session(session),
        max_age=SESSION_MAX_AGE,
        httponly=True,
        secure=is_secure_request(request),
        samesite="strict",
        path="/",
    )


def require_admin(request: Request) -> AdminSession:
    """FR-21：管理接口统一鉴权依赖，未登录或会话失效返回 403。"""
    session = read_session(request.cookies.get(SESSION_COOKIE_NAME))
    if session is None:
        raise HTTPException(status_code=403, detail="Forbidden")
    return session
