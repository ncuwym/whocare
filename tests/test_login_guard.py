"""FR-10：同 IP 失败 5 次锁 15 分钟的单元测试。"""

import pytest

from app.login_guard import LOCK_SECONDS, LoginGuard


def test_guard_locks_ip_after_five_failures() -> None:
    guard = LoginGuard()
    for _ in range(4):
        guard.record_failure("1.2.3.4")
        assert guard.is_locked("1.2.3.4") is False

    guard.record_failure("1.2.3.4")
    assert guard.is_locked("1.2.3.4") is True
    assert 0 < guard.remaining_lock_seconds("1.2.3.4") <= LOCK_SECONDS


def test_guard_isolates_ips() -> None:
    guard = LoginGuard()
    for _ in range(5):
        guard.record_failure("1.2.3.4")

    assert guard.is_locked("1.2.3.4") is True
    assert guard.is_locked("5.6.7.8") is False


def test_guard_clear_resets_failures() -> None:
    guard = LoginGuard()
    for _ in range(5):
        guard.record_failure("1.2.3.4")
    assert guard.is_locked("1.2.3.4") is True

    guard.clear("1.2.3.4")
    assert guard.is_locked("1.2.3.4") is False
    for _ in range(4):
        guard.record_failure("1.2.3.4")
    assert guard.is_locked("1.2.3.4") is False


def test_guard_lock_expires_with_shortened_duration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.login_guard.LOCK_SECONDS", 1)
    guard = LoginGuard()
    for _ in range(5):
        guard.record_failure("1.2.3.4")
    assert guard.is_locked("1.2.3.4") is True

    guard._attempts["1.2.3.4"].locked_until = 0
    assert guard.is_locked("1.2.3.4") is False
