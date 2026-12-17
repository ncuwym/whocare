"""AC-01/FR-01~FR-07：访客免登录三级浏览与 404 集成测试。"""

from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
pytest.importorskip("jinja2")

from fastapi.testclient import TestClient  # noqa: E402

from app.content import ContentStore  # noqa: E402
from app.main import app  # noqa: E402


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def browsing_client(tmp_path: Path):
    original_store = app.state.store
    upstream = tmp_path / "content"
    local = tmp_path / "content-local"

    _write(
        upstream / "courses.json",
        '[{"code":"linux","name":"Linux 运维基础","order":1,"desc":"命令行与权限"}]',
    )
    _write(
        upstream / "linux" / "01-setup" / "01-why-linux.md",
        "---\ntitle: 为什么要学 Linux\norder: 1\nsummary: 入门说明\n"
        "tags: [Linux, 入门]\nupdated: 2026-12-13\ndraft: false\n---\n\n"
        "## 学习目标\n\n- 知道 Linux 的用途\n\n"
        "## 正文\n\n```bash\nuname -a\n```\n",
    )
    _write(
        upstream / "linux" / "01-setup" / "02-hidden.md",
        "---\ntitle: 已隐藏知识点\norder: 2\n---\n\n不应可见\n",
    )
    _write(local / "linux" / "01-setup" / "02-hidden.md.deleted", "")
    _write(upstream / "images" / "demo.txt", "upstream")
    _write(local / "images" / "demo.txt", "local")

    app.state.store = ContentStore(upstream, local)
    client = TestClient(app)
    try:
        yield client, local
    finally:
        app.state.store = original_store


def test_visitor_can_browse_course_chapter_lesson(browsing_client) -> None:
    client, _ = browsing_client

    home = client.get("/")
    assert home.status_code == 200
    assert "Linux 运维基础" in home.text
    assert "/courses/linux" in home.text
    assert "尚未实现" not in home.text

    course = client.get("/courses/linux")
    assert course.status_code == 200
    assert "/courses/linux/01-setup" in course.text
    assert "为什么要学 Linux" in course.text

    chapter = client.get("/courses/linux/01-setup")
    assert chapter.status_code == 200
    assert "/learn/linux/01-setup/01-why-linux" in chapter.text

    lesson = client.get("/learn/linux/01-setup/01-why-linux")
    assert lesson.status_code == 200
    assert "为什么要学 Linux" in lesson.text
    assert 'id="toc_1"' in lesson.text
    assert 'href="#toc_1"' in lesson.text
    assert "uname -a" in lesson.text
    assert "<pre" in lesson.text


def test_hidden_and_missing_content_return_404(browsing_client) -> None:
    client, _ = browsing_client

    assert client.get("/courses/not-found").status_code == 404
    assert client.get("/courses/linux/99-missing").status_code == 404
    assert client.get("/learn/linux/01-setup/02-hidden").status_code == 404
    assert client.get("/learn/linux/01-setup/99-missing").status_code == 404
    assert client.get("/learn/linux/..%2f..%2fetc/passwd").status_code == 404


def test_reload_rebuilds_index_after_local_change(browsing_client) -> None:
    client, local = browsing_client
    assert "Java 运维" not in client.get("/").text

    _write(
        local / "courses.json",
        '[{"code":"java","name":"Java 运维","order":9,"desc":"JVM 排障"}]',
    )
    response = client.post("/api/reload")

    assert response.status_code == 200
    assert response.json()["courses"] == 2
    assert "Java 运维" in client.get("/").text


def test_image_route_prefers_local_and_rejects_traversal(browsing_client) -> None:
    client, _ = browsing_client

    response = client.get("/content/images/demo.txt")
    assert response.status_code == 200
    assert response.text == "local"
    assert client.get("/content/images/%2e%2e/courses.json").status_code == 404


def test_rendered_lesson_never_emits_script_or_raw_html_tags(browsing_client) -> None:
    """FR-24：恶意 Markdown 经完整渲染链路后不得产生可执行标签。"""
    client, local = browsing_client
    _write(
        local / "linux" / "01-setup" / "05-xss.md",
        "---\ntitle: 消毒测试\norder: 5\n---\n\n"
        "<script>alert(1)</script>\n\n<img src=x onerror=alert(1)>\n",
    )

    response = client.get("/learn/linux/01-setup/05-xss")
    assert response.status_code == 200
    article = response.text.split('<article class="article-content">', 1)[1].split("</article>", 1)[0]
    assert "<script" not in article
    assert "<img" not in article
