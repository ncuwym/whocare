#!/usr/bin/env python3
"""生成管理员密码哈希，输出到标准输出，供 WHOCARE_ADMIN_PASSWORD_HASH 环境变量使用。"""

import getpass
import hashlib
import secrets

ITERATIONS = 200_000


def main() -> None:
    password = getpass.getpass("管理员密码: ").encode("utf-8")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password, salt, ITERATIONS)
    print(f"pbkdf2_sha256${ITERATIONS}${salt.hex()}${digest.hex()}")


if __name__ == "__main__":
    main()
