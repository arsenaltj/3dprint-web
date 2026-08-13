import functools
import secrets
import time
from collections import defaultdict, deque

from flask import Blueprint, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from .db import get_db

bp = Blueprint("auth", __name__, url_prefix="/admin")
_login_attempts = defaultdict(deque)


@bp.before_app_request
def load_logged_in_user():
    user_id = session.get("user_id")
    g.user = None if user_id is None else get_db().execute(
        "SELECT id, username, role FROM admin_users WHERE id=? AND enabled=1", (user_id,)
    ).fetchone()
    if user_id is not None and g.user is None:
        session.clear()


def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


def validate_csrf():
    token = request.form.get("csrf_token", "")
    if not token or not secrets.compare_digest(token, session.get("csrf_token", "")):
        abort(400, "Invalid CSRF token")


def login_required(view):
    @functools.wraps(view)
    def wrapped_view(**kwargs):
        if g.user is None:
            return redirect(url_for("auth.login", next=request.path))
        return view(**kwargs)
    return wrapped_view


def owner_required(view):
    @functools.wraps(view)
    @login_required
    def wrapped_view(**kwargs):
        if g.user["role"] != "owner":
            abort(403)
        return view(**kwargs)
    return wrapped_view


def _rate_limited(ip):
    now = time.monotonic()
    attempts = _login_attempts[ip]
    while attempts and now - attempts[0] > 300:
        attempts.popleft()
    return len(attempts) >= 8


@bp.route("/login", methods=("GET", "POST"))
def login():
    if g.user:
        return redirect(url_for("admin.dashboard"))
    if request.method == "POST":
        validate_csrf()
        # Caddy is the only network peer because Gunicorn listens on loopback.
        ip = request.headers.get("X-Forwarded-For", request.remote_addr or "unknown").split(",")[0].strip()
        if _rate_limited(ip):
            flash("???????????????", "error")
            return render_template("auth/login.html"), 429
        user = get_db().execute(
            "SELECT * FROM admin_users WHERE username=? AND enabled=1", (request.form.get("username", ""),)
        ).fetchone()
        if user is None or not check_password_hash(user["password_hash"], request.form.get("password", "")):
            _login_attempts[ip].append(time.monotonic())
            flash("??????????", "error")
        else:
            _login_attempts.pop(ip, None)
            session.clear()
            session.permanent = True
            session["user_id"] = user["id"]
            csrf_token()
            get_db().execute(
                "UPDATE admin_users SET last_login_at=CURRENT_TIMESTAMP WHERE id=?", (user["id"],)
            )
            get_db().execute(
                "INSERT INTO audit_log (actor_id,actor_username,action,object_type,object_id,ip_address) "
                "VALUES (?,?, 'login','session','',?)",
                (user["id"], user["username"], ip),
            )
            get_db().commit()
            return redirect(url_for("admin.dashboard"))
    return render_template("auth/login.html")


@bp.post("/logout")
@login_required
def logout():
    validate_csrf()
    session.clear()
    return redirect(url_for("public.home"))


def init_app(app):
    app.jinja_env.globals["csrf_token"] = csrf_token
