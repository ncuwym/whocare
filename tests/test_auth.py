"""FR-10/FR-21：签名会话与会话 Cookie 属性单元测试。"""

from typing import Dict, List, Optional, Tuple

import pytest
from fastapi import HTTPException
from starlette.requests import Request
from starlette.responses import Response

from app import auth
from app.password import verify_password


def _make_request(
    headers: Optional[Dict[str, str]] = None,
    cookies: Optional[Dict[str, str]] = None,
) -> Request:
    raw_headers: List[Tuple[bytes, bytes]] = []
    for name, value in (headers or {}).items():
        raw_headers.append((name.lower().encode(), value.encode()))
    if cookies:
        cookie_header = "; ".join(f"{key}={value}" for key, value in cookies.items())
        raw_headers.append((b"cookie", cookie_header.encode()))
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/admin/login",
        "scheme": "http",
        "headers": raw_headers,
        "query_string": b"",
        "client": ("127.0.0.1", 12345),
        "server": ("testserver", 80),
        "root_path": "",
    }
    return Request(scope)


def _hash_for(password: str) -> str:
    import hashlib

    salt = b"0123456789abcdef"
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 1000)
    return f"pbkdf2_sha256$1000${salt.hex()}${digest.hex()}"


def test_create_sign_and_read_session_roundtrip(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(auth.SECRET_KEY_ENV, "unit-test-secret")
    session = auth.create_session()

    assert len(session.token) >= 32
    assert auth.read_session(auth.sign_session(session)).token == session.token


def test_read_session_rejects_tampered_and_missing_cookie(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(auth.SECRET_KEY_ENV, "unit-test-secret")
    cookie = auth.sign_session(auth.create_session())
    assert auth.read_session(cookie[:-3] + "aaa") is None
    assert auth.read_session(None) is None
    assert auth.read_session("not-a-signature") is None


def test_read_session_rejects_expired_cookie(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(auth.SECRET_KEY_ENV, "unit-test-secret")
    monkeypatch.setattr(auth, "SESSION_MAX_AGE", -1)
    cookie = auth.sign_session(auth.create_session())
    assert auth.read_session(cookie) is None


def test_session_cookie_has_httponly_samesite_and_eight_hour_max_age(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(auth.SECRET_KEY_ENV, "unit-test-secret")
    response = Response()
    auth.set_session_cookie(response, auth.create_session(), _make_request())
    header = response.headers["set-cookie"]

    assert f"{auth.SESSION_COOKIE_NAME}=" in header
    assert "HttpOnly" in header
    assert "SameSite=strict" in header
    assert "Max-Age=28800" in header
    assert "Secure" not in header


def test_session_cookie_is_secure_when_forwarded_proto_is_https(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(auth.SECRET_KEY_ENV, "unit-test-secret")
    response = Response()
    request = _make_request({"X-Forwarded-Proto": "https, http"})
    auth.set_session_cookie(response, auth.create_session(), request)

    assert "Secure" in response.headers["set-cookie"]


def test_require_admin_rejects_missing_session() -> None:
    with pytest.raises(HTTPException) as error:
        auth.require_admin(_make_request())
    assert error.value.status_code == 403


def test_verify_password_accepts_matching_hash_and_rejects_wrong(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WHOCARE_ADMIN_PASSWORD_HASH", _hash_for("correct-horse"))
    assert verify_password("correct-horse") is True
    assert verify_password("wrong") is False


def test_verify_password_rejects_missing_or_malformed_hash(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("WHOCARE_ADMIN_PASSWORD_HASH", raising=False)
    assert verify_password("anything") is False
    monkeypatch.setenv("WHOCARE_ADMIN_PASSWORD_HASH", "garbage")
    assert verify_password("anything") is False
