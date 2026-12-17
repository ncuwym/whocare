"""FR-10：管理员密码哈希校验。

哈希由 scripts/hash_password.py 生成，格式为
``pbkdf2_sha256$<iterations>$<salt_hex>$<digest_hex>``，
通过环境变量 WHOCARE_ADMIN_PASSWORD_HASH 注入，仓库和代码中不存明文或默认密码。
负责人可直接替换本模块实现，保持 verify_password 签名不变即可。
"""

import hashlib
import hmac
import os

PASSWORD_HASH_ENV = "WHOCARE_ADMIN_PASSWORD_HASH"
_ALGORITHM = "pbkdf2_sha256"


def verify_password(password: str) -> bool:
    """FR-10：用 PBKDF2-HMAC-SHA256 与恒定时间比较校验管理员密码。"""
    stored = os.getenv(PASSWORD_HASH_ENV, "")
    parts = stored.split("$")
    if len(parts) != 4 or parts[0] != _ALGORITHM:
        return False
    try:
        iterations = int(parts[1])
        salt = bytes.fromhex(parts[2])
        expected = bytes.fromhex(parts[3])
    except ValueError:
        return False
    if iterations <= 0 or not expected:
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(actual, expected)
