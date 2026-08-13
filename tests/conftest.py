import os
import tempfile

import pytest
from werkzeug.security import generate_password_hash

from app import create_app
from app.db import get_db, init_db


@pytest.fixture()
def app():
    temp_dir = tempfile.mkdtemp(prefix="3dprint-beer-test-")
    database = os.path.join(temp_dir, "test.sqlite3")
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-secret",
        "DATABASE": database,
        "UPLOAD_FOLDER": os.path.join(temp_dir, "uploads"),
        "DOWNLOAD_FOLDER": os.path.join(temp_dir, "downloads"),
        "SESSION_COOKIE_SECURE": False,
    })
    with app.app_context():
        init_db()
        get_db().execute(
            "INSERT INTO admin_users (id,username,password_hash,role,enabled) VALUES (1,'admin',?,'owner',1)",
            (generate_password_hash("correct-horse-battery-staple"),),
        )
        get_db().commit()
    yield app


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def csrf(client):
    client.get("/admin/login")
    with client.session_transaction() as session:
        return session["csrf_token"]


@pytest.fixture()
def auth_client(client, csrf):
    response = client.post("/admin/login", data={
        "csrf_token": csrf,
        "username": "admin",
        "password": "correct-horse-battery-staple",
    })
    assert response.status_code == 302
    return client


@pytest.fixture()
def publisher_client(app, client, csrf):
    with app.app_context():
        get_db().execute(
            "INSERT INTO admin_users (username,password_hash,role,enabled) VALUES ('sl',?,'publisher',1)",
            (generate_password_hash("publisher-secure-password"),),
        )
        get_db().commit()
    response = client.post("/admin/login", data={
        "csrf_token": csrf, "username": "sl", "password": "publisher-secure-password",
    })
    assert response.status_code == 302
    return client
