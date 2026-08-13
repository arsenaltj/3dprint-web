def test_admin_requires_login(client):
    response = client.get("/admin/")
    assert response.status_code == 302
    assert "/admin/login" in response.headers["Location"]


def test_login_rejects_bad_csrf(client):
    response = client.post("/admin/login", data={"username": "admin", "password": "bad"})
    assert response.status_code == 400


def test_login_and_logout(client, csrf):
    response = client.post("/admin/login", data={
        "csrf_token": csrf, "username": "admin", "password": "correct-horse-battery-staple"
    }, follow_redirects=True)
    assert response.status_code == 200
    assert "内容控制台" in response.text
    with client.session_transaction() as session:
        token = session["csrf_token"]
    response = client.post("/admin/logout", data={"csrf_token": token})
    assert response.status_code == 302
    assert client.get("/admin/").status_code == 302


def test_logout_requires_csrf(auth_client):
    assert auth_client.post("/admin/logout").status_code == 400


def test_disabled_user_cannot_login(app, client, csrf):
    from app.db import get_db
    from werkzeug.security import generate_password_hash
    with app.app_context():
        get_db().execute(
            "INSERT INTO admin_users (username,password_hash,role,enabled) VALUES ('disabled',?,'publisher',0)",
            (generate_password_hash("disabled-user-password"),),
        )
        get_db().commit()
    response = client.post("/admin/login", data={
        "csrf_token": csrf, "username": "disabled", "password": "disabled-user-password",
    }, follow_redirects=True)
    assert "用户名或密码不正确" in response.text
