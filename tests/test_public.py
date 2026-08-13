from app.content import render_markdown
from app.db import get_db


def test_health(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json["status"] == "ok"


def test_home_renders(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "让想法" in response.text


def test_public_query_hides_drafts_and_private_content(app, client):
    with app.app_context():
        db = get_db()
        db.executemany(
            "INSERT INTO content (kind,slug,title,status,visibility) VALUES ('article',?,?,?,?)",
            [("published", "公开文章", "published", "public"),
             ("draft", "草稿文章", "draft", "public"),
             ("private", "私有文章", "published", "private")],
        )
        db.commit()
    response = client.get("/knowledge")
    assert "公开文章" in response.text
    assert "草稿文章" not in response.text
    assert "私有文章" not in response.text
    assert client.get("/knowledge/draft").status_code == 404
    assert client.get("/knowledge/private").status_code == 404


def test_markdown_removes_unsafe_html():
    rendered = str(render_markdown("# Safe\n<script>alert(1)</script>[x](javascript:alert(2))"))
    assert "<h1>Safe</h1>" in rendered
    assert "<script" not in rendered
    assert "javascript:" not in rendered


def test_markdown_allows_local_media_images():
    rendered = str(render_markdown("![第一层](/media/example.png)"))
    assert 'src="/media/example.png"' in rendered
    assert 'alt="第一层"' in rendered


def test_robots_blocks_admin(client):
    response = client.get("/robots.txt")
    assert "Disallow: /admin" in response.text


def test_security_headers(client):
    response = client.get("/")
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]


def test_admin_is_not_cached_or_indexed(client):
    response = client.get("/admin/login")
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Robots-Tag"] == "noindex, nofollow"
