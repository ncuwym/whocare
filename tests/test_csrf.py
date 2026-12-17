"""FR-22：预会话 CSRF token 生成、验签与缺失拒绝的单元测试。"""

import asyncio
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlencode

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app import csrf


def _make_form_request(
    data: Dict[str, str],
    cookies: Optional[Dict[str, str]] = None,
) -> Request:
    body = urlencode(data).encode()
    raw_headers: List[Tuple[bytes, bytes]] = [
        (b"content-type", b"application/x-www-form-urlencoded"),
        (b"content-length", str(len(body)).encode()),
    ]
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

    async def receive() -> dict:
        return {"type": "http.request", "body": body, "more_body": False}

    return Request(scope, receive)


def test_generate_csrf_token_is_unique() -> None:
    assert csrf.generate_csrf_token() != csrf.generate_csrf_token()


def test_sign_and_read_csrf_cookie_roundtrip(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WHOCARE_SECRET_KEY", "unit-test-secret")
    token = csrf.generate_csrf_token()
    assert csrf.read_csrf_cookie(csrf.sign_csrf_token(token)) == token
    assert csrf.read_csrf_cookie(csrf.sign_csrf_token(token) + "x") is None
    assert csrf.read_csrf_cookie(None) is None


def test_require_csrf_rejects_missing_or_wrong_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WHOCARE_SECRET_KEY", "unit-test-secret")
    token = csrf.generate_csrf_token()
    cookies = {csrf.CSRF_COOKIE_NAME: csrf.sign_csrf_token(token)}

    with pytest.raises(HTTPException) as missing:
        asyncio.run(csrf.require_csrf(_make_form_request({}, cookies)))
    assert missing.value.status_code == 403

    with pytest.raises(HTTPException) as wrong:
        asyncio.run(
            csrf.require_csrf(_make_form_request({csrf.CSRF_FIELD: "wrong"}, cookies))
        )
    assert wrong.value.status_code == 403


def test_require_csrf_accepts_matching_prelogin_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WHOCARE_SECRET_KEY", "unit-test-secret")
    token = csrf.generate_csrf_token()
    cookies = {csrf.CSRF_COOKIE_NAME: csrf.sign_csrf_token(token)}
    request = _make_form_request({csrf.CSRF_FIELD: token}, cookies)
    asyncio.run(csrf.require_csrf(request))
