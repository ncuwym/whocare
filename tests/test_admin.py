"""FR-10/FR-21/FR-22/AC-06：管理登录、CSRF 与失败锁定的接口测试。"""

import hashlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from app import auth, csrf  # noqa: E402
from app.audit import (  # noqa: E402
    ACTION_LOGIN_FAILURE,
    ACTION_LOGIN_LOCKED,
    ACTION_LOGIN_SUCCESS,
    AuditLogger,
)
from app.login_guard import LoginGuard  # noqa: E402
from app.main import app  # noqa: E402

PASSWORD = "correct-horse"


def _make_hash(password: str) -> str:
    salt = b"0123456789abcdef"
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 1000)
    return f"pbkdf2_sha256$1000${salt.hex()}${digest.hex()}"


@pytest.fixture
def admin_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("WHOCARE_SECRET_KEY", "unit-test-secret")
    monkeypatch.setenv("WHOCARE_ADMIN_PASSWORD_HASH", _make_hash(PASSWORD))
    original_guard = app.state.login_guard
    original_audit = app.state.audit
    app.state.login_guard = LoginGuard()
    app.state.audit = AuditLogger(tmp_path / "admin.log")
    client = TestClient(app)
    try:
        yield client, app.state.login_guard, app.state.audit
    finally:
        app.state.login_guard = original_guard
        app.state.audit = original_audit


def _login_page_token(client: TestClient) -> str:
    page = client.get("/admin/login")
    assert page.status_code == 200
    signed = client.cookies.get(csrf.CSRF_COOKIE_NAME)
    token = csrf.read_csrf_cookie(signed)
    assert token is not None
    assert f'value="{token}"' in page.text
    return token


def test_login_page_issues_prelogin_csrf_cookie_and_hidden_field(admin_client) -> None:
    client, _, _ = admin_client
    assert _login_page_token(client)


def test_admin_post_without_csrf_token_returns_403(admin_client) -> None:
    client, guard, _ = admin_client
    response = client.post("/api/admin/login", data={"password": PASSWORD})

    assert response.status_code == 403
    assert guard.remaining_lock_seconds("testclient") == 0


def test_successful_login_sets_session_cookie_and_logs(admin_client) -> None:
    client, _, audit = admin_client
    token = _login_page_token(client)

    response = client.post(
        "/api/admin/login",
        data={"password": PASSWORD, csrf.CSRF_FIELD: token},
    )
    assert response.status_code == 200
    cookies = response.headers.get_list("set-cookie")
    session_cookie = next(
        item for item in cookies if item.startswith(f"{auth.SESSION_COOKIE_NAME}=")
    )
    assert "HttpOnly" in session_cookie
    assert "SameSite=strict" in session_cookie
    assert "Max-Age=28800" in session_cookie
    assert client.get("/admin").status_code == 200

    records = [line for line in audit.path.read_text(encoding="utf-8").splitlines()]
    assert any(ACTION_LOGIN_SUCCESS in line for line in records)


def test_visitor_cannot_access_admin_page(admin_client) -> None:
    client, _, _ = admin_client
    assert client.get("/admin").status_code == 403


def test_five_failed_logins_lock_ip_with_429_and_retry_after(admin_client) -> None:
    client, _, audit = admin_client
    token = _login_page_token(client)

    statuses = [
        client.post(
            "/api/admin/login",
            data={"password": "wrong", csrf.CSRF_FIELD: token},
        ).status_code
        for _ in range(5)
    ]
    assert statuses == [401, 401, 401, 401, 429]

    locked = client.post(
        "/api/admin/login",
        data={"password": PASSWORD, csrf.CSRF_FIELD: token},
    )
    assert locked.status_code == 429
    assert int(locked.headers["Retry-After"]) > 0

    text = audit.path.read_text(encoding="utf-8")
    assert text.count(ACTION_LOGIN_FAILURE) == 5
    assert ACTION_LOGIN_LOCKED in text
