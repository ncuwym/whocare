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

## 内容目录

- `content/`：Git 上游，只读，批量维护
- `content-local/`：管理后台写入，覆盖同名内容，隐藏标记也放这里

具体规则见 `docs/02-详细设计说明书.md` 和 `docs/03-模型设计说明书.md`。
