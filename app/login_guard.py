"""FR-10：同一 IP 登录失败次数限制与锁定时长。

单 worker 但同步路由运行在线程池中，因此用 threading.Lock 保护计数。
锁定期满后计数清零，重新获得 5 次尝试机会。
"""

import math
import threading
import time
from dataclasses import dataclass

MAX_FAILED_ATTEMPTS = 5
LOCK_SECONDS = 15 * 60


@dataclass
class _Attempt:
    """单个 IP 的失败计数与锁定截止时间。"""

    failures: int = 0
    locked_until: float = 0.0


class LoginGuard:
    """FR-10：同 IP 失败 5 次锁 15 分钟。"""

    def __init__(self) -> None:
        self._attempts: dict[str, _Attempt] = {}
        self._lock = threading.Lock()

    def remaining_lock_seconds(self, ip: str) -> int:
        """FR-10：返回剩余锁定秒数，供 Retry-After 使用；未锁定返回 0。"""
        now = time.monotonic()
        with self._lock:
            attempt = self._attempts.get(ip)
            if attempt is None:
                return 0
            if attempt.locked_until <= now:
                if attempt.locked_until:
                    self._attempts.pop(ip, None)
                return 0
            return max(1, math.ceil(attempt.locked_until - now))

    def is_locked(self, ip: str) -> bool:
        """FR-10：判断该 IP 当前是否处于锁定期。"""
        return self.remaining_lock_seconds(ip) > 0

    def record_failure(self, ip: str) -> None:
        """FR-10：记录一次失败；累计第 5 次时启动 15 分钟锁定。"""
        now = time.monotonic()
        with self._lock:
            attempt = self._attempts.setdefault(ip, _Attempt())
            if attempt.locked_until > now:
                return
            attempt.failures += 1
            if attempt.failures >= MAX_FAILED_ATTEMPTS:
                attempt.locked_until = now + LOCK_SECONDS
                attempt.failures = 0

    def clear(self, ip: str) -> None:
        """FR-10：登录成功后清除该 IP 的失败记录。"""
        with self._lock:
            self._attempts.pop(ip, None)
