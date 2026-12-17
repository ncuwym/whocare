"""FR-25：管理操作审计日志。

每条记录只含时间、IP、动作、路径，绝不写入密码或正文内容。
物理文件为 data/admin.log，运行时生成，已被 .gitignore 排除。
"""

import json
import threading
from datetime import datetime, timezone
from pathlib import Path

ACTION_LOGIN_SUCCESS = "login_success"
ACTION_LOGIN_FAILURE = "login_failure"
ACTION_LOGIN_LOCKED = "login_locked"
ACTION_CREATE_COURSE = "create_course"
ACTION_SAVE_LESSON = "save_lesson"
ACTION_HIDE_LESSON = "hide_lesson"


class AuditLogger:
    """FR-25：以 JSONL 追加方式记录管理操作，单worker 内用锁保证不交错。"""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()

    def append(self, ip: str, action: str, path: str) -> None:
        """FR-25：追加一条审计记录（时间/IP/动作/路径）。"""
        record = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "ip": ip,
            "action": action,
            "path": path,
        }
        line = json.dumps(record, ensure_ascii=False)
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(line + "\n")
