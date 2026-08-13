from app.db import get_db
from io import BytesIO


def token(client):
    with client.session_transaction() as session:
        return session["csrf_token"]


def test_create_edit_and_delete_content(app, auth_client):
    response = auth_client.post("/admin/content/new", data={
        "csrf_token": token(auth_client), "kind": "article", "slug": "test-guide",
        "title": "????", "summary": "??", "body": "## ??", "status": "published",
        "visibility": "public", "featured": "1",
    })
    assert response.status_code == 302
    assert "????" in auth_client.get("/knowledge").text
    with app.app_context():
        item_id = get_db().execute("SELECT id FROM content WHERE slug='test-guide'").fetchone()[0]
    response = auth_client.post(f"/admin/content/{item_id}/edit", data={
        "csrf_token": token(auth_client), "kind": "article", "slug": "test-guide",
        "title": "????", "summary": "??", "body": "??", "status": "draft",
        "visibility": "public",
    })
    assert response.status_code == 302
    assert "????" not in auth_client.get("/knowledge").text
    response = auth_client.post(f"/admin/content/{item_id}/delete", data={"csrf_token": token(auth_client)})
    assert response.status_code == 302
    with app.app_context():
        assert get_db().execute("SELECT 1 FROM content WHERE id=?", (item_id,)).fetchone() is None


def test_create_roadmap_and_hide_from_public(app, auth_client):
    response = auth_client.post("/admin/roadmap/new", data={
        "csrf_token": token(auth_client), "title": "????", "goal": "????",
        "status": "active", "progress": "25", "sort_order": "1",
    })
    assert response.status_code == 302
    assert "????" not in auth_client.get("/progress").text
    with app.app_context():
        row = get_db().execute("SELECT * FROM roadmap WHERE title='????'").fetchone()
        assert row["is_public"] == 0


def test_password_change_requires_current_password(auth_client):
    response = auth_client.post("/admin/settings", data={
        "csrf_token": token(auth_client), "current_password": "wrong",
        "new_password": "a-secure-new-password", "confirm_password": "a-secure-new-password",
    }, follow_redirects=True)
    assert "???????" in response.text


def test_media_upload_checks_magic_bytes_and_serves_image(app, auth_client):
    response = auth_client.post("/admin/media", data={
        "csrf_token": token(auth_client),
        "image": (BytesIO(b"not an image"), "fake.png", "image/png"),
    }, content_type="multipart/form-data", follow_redirects=True)
    assert "???" in response.text
    png = b"\x89PNG\r\n\x1a\n" + b"test-image-data"
    response = auth_client.post("/admin/media", data={
        "csrf_token": token(auth_client),
        "image": (BytesIO(png), "layer.png", "image/png"),
    }, content_type="multipart/form-data")
    assert response.status_code == 302
    with app.app_context():
        row = get_db().execute("SELECT * FROM media").fetchone()
        filename = row["filename"]
    image = auth_client.get(f"/media/{filename}")
    assert image.status_code == 200
    assert image.data == png


def test_publisher_can_publish_but_cannot_manage_users(publisher_client):
    response = publisher_client.post("/admin/content/new", data={
        "csrf_token": token(publisher_client), "kind": "article", "slug": "publisher-post",
        "title": "??????", "summary": "??", "body": "??",
        "status": "published", "visibility": "public",
    })
    assert response.status_code == 302
    assert "??????" in publisher_client.get("/knowledge").text
    assert publisher_client.get("/admin/users").status_code == 403
    assert publisher_client.get("/admin/audit").status_code == 403


def test_owner_creates_and_disables_publisher(app, auth_client):
    response = auth_client.post("/admin/users", data={
        "csrf_token": token(auth_client), "username": "colleague",
        "password": "colleague-secure-password", "role": "publisher",
    })
    assert response.status_code == 302
    with app.app_context():
        user = get_db().execute("SELECT * FROM admin_users WHERE username='colleague'").fetchone()
        assert user["role"] == "publisher"
        user_id = user["id"]
    response = auth_client.post(f"/admin/users/{user_id}/toggle", data={"csrf_token": token(auth_client)})
    assert response.status_code == 302
    with app.app_context():
        assert get_db().execute("SELECT enabled FROM admin_users WHERE id=?", (user_id,)).fetchone()[0] == 0
        actions = [row[0] for row in get_db().execute("SELECT action FROM audit_log")]
        assert "create" in actions and "disable" in actions


def test_single_user_schema_migrates_without_changing_password(tmp_path):
    import sqlite3
    from app.db import migrate_admin_users
    db = sqlite3.connect(tmp_path / "legacy.sqlite3")
    db.executescript("""
        CREATE TABLE admin_users (
          id INTEGER PRIMARY KEY CHECK (id = 1), username TEXT NOT NULL UNIQUE,
          password_hash TEXT NOT NULL, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        INSERT INTO admin_users (id,username,password_hash) VALUES (1,'admin','unchanged-hash');
    """)
    migrate_admin_users(db)
    db.row_factory = sqlite3.Row
    owner = db.execute("SELECT * FROM admin_users WHERE id=1").fetchone()
    assert owner["password_hash"] == "unchanged-hash"
    assert owner["role"] == "owner"
    assert owner["enabled"] == 1
    db.execute("INSERT INTO admin_users (username,password_hash,role) VALUES ('sl','hash','publisher')")
    db.commit()
