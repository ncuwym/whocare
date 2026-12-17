# whocare

面向二本大学生的运维知识学习站：管理员维护 Markdown，访客免登录浏览渲染后的 HTML。

项目同时作为软件工程教学载体，按阶段产出编号文档。

## 工程文档

- `docs/01-需求规格说明书.md`
- `docs/02-详细设计说明书.md`
- `docs/03-模型设计说明书.md`
- `docs/04-编码规范.md`
- `docs/05-测试用例.md`
- `docs/06-迭代计划.md`

## 本地开发

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

访问 `http://127.0.0.1:8000/health` 返回 `{"status":"ok"}` 即表示骨架可运行。

## 环境变量

| 变量 | 用途 | 本地测试 |
|---|---|---|
| `WHOCARE_ADMIN_PASSWORD_HASH` | 管理员密码哈希，`pbkdf2_sha256$<iterations>$<salt_hex>$<digest_hex>` | 测试用 `hashlib.pbkdf2_hmac` 生成并注入；未设置时所有密码校验失败 |
| `WHOCARE_SECRET_KEY` | 会话与 CSRF token 签名密钥 | 未设置时使用开发环境兜底值，生产环境必须显式配置 |

生成密码哈希（不要把明文写进仓库或聊天记录）：

```bash
python scripts/hash_password.py
```

管理入口：`GET /admin/login` 领取预会话 CSRF token，`POST /api/admin/login` 提交密码与 `csrf_token`；成功后下发 8 小时会话 Cookie。同 IP 连续失败 5 次锁定 15 分钟，返回 429 + `Retry-After`。Cookie 的 `Secure` 属性按 `X-Forwarded-Proto` 判定，反代需传递该请求头。

## 测试

```bash
pytest -q
```

当前基线：`71 passed`，0 failed。I2 结果详见 `docs/05-测试用例.md`。

## 内容目录

- `content/`：Git 上游，只读，批量维护
- `content-local/`：管理后台写入，覆盖同名内容，隐藏标记也放这里

具体规则见 `docs/02-详细设计说明书.md` 和 `docs/03-模型设计说明书.md`。
