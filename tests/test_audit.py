"""FR-25：审计日志只记录时间/IP/动作/路径且不记密码与正文。"""

import json
from pathlib import Path

from app.audit import ACTION_LOGIN_SUCCESS, ACTION_SAVE_LESSON, AuditLogger


def test_audit_logger_appends_jsonl_records(tmp_path: Path) -> None:
    log_path = tmp_path / "data" / "admin.log"
    logger = AuditLogger(log_path)

    logger.append("127.0.0.1", ACTION_LOGIN_SUCCESS, "/api/admin/login")
    logger.append("127.0.0.1", ACTION_SAVE_LESSON, "linux/01-setup/01-why-linux.md")

    lines = log_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    first, second = (json.loads(line) for line in lines)
    assert first["ip"] == "127.0.0.1"
    assert first["action"] == ACTION_LOGIN_SUCCESS
    assert first["path"] == "/api/admin/login"
    assert "ts" in first
    assert second["action"] == ACTION_SAVE_LESSON


def test_audit_logger_never_records_password_or_body(tmp_path: Path) -> None:
    log_path = tmp_path / "admin.log"
    AuditLogger(log_path).append("127.0.0.1", "login_failure", "/api/admin/login")

    text = log_path.read_text(encoding="utf-8")
    assert "password" not in text
    assert "secret" not in text
