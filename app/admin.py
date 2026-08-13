import sqlite3
import uuid
from datetime import datetime, timezone

from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, url_for
from pathlib import Path
from werkzeug.security import check_password_hash, generate_password_hash

from .auth import login_required, owner_required, validate_csrf
from .content import normalize_slug
from .db import get_db

bp = Blueprint("admin", __name__, url_prefix="/admin")
CONTENT_KINDS = {
    "article": "????",
    "update": "????",
    "document": "????",
    "internal": "????",
}
IMAGE_SIGNATURES = {
    "image/png": (b"\x89PNG\r\n\x1a\n",),
    "image/jpeg": (b"\xff\xd8\xff",),
    "image/webp": (b"RIFF",),
}
IMAGE_EXTENSIONS = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _audit(action, object_type, object_id="", summary=""):
    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "").split(",")[0].strip()
    get_db().execute(
        "INSERT INTO audit_log (actor_id,actor_username,action,object_type,object_id,summary,ip_address) "
        "VALUES (?,?,?,?,?,?,?)",
        (g.user["id"], g.user["username"], action, object_type, str(object_id), summary[:500], ip[:64]),
    )


def _content_from_form():
    kind = request.form.get("kind", "article")
    title = request.form.get("title", "").strip()
    slug = normalize_slug(request.form.get("slug", ""))
    if kind not in CONTENT_KINDS or not title or not slug:
        raise ValueError("???????????????")
    status = request.form.get("status", "draft")
    visibility = request.form.get("visibility", "public")
    if status not in {"draft", "published"} or visibility not in {"public", "private"}:
        raise ValueError("???????")
    return {
        "kind": kind,
        "slug": slug,
        "title": title,
        "summary": request.form.get("summary", "").strip(),
        "body": request.form.get("body", "").strip(),
        "category": request.form.get("category", "").strip(),
        "tags": request.form.get("tags", "").strip(),
        "difficulty": request.form.get("difficulty", "").strip(),
        "status": status,
        "visibility": visibility,
        "featured": 1 if request.form.get("featured") == "1" else 0,
    }


def _roadmap_from_form():
    title = request.form.get("title", "").strip()
    if not title:
        raise ValueError("?????????")
    try:
        progress = int(request.form.get("progress", "0"))
        sort_order = int(request.form.get("sort_order", "0"))
    except ValueError as error:
        raise ValueError("???????????") from error
    status = request.form.get("status", "planned")
    if not 0 <= progress <= 100 or status not in {"planned", "active", "done", "paused"}:
        raise ValueError("???????????")
    return {
        "title": title,
        "goal": request.form.get("goal", "").strip(),
        "status": status,
        "progress": progress,
        "period": request.form.get("period", "").strip(),
        "public_note": request.form.get("public_note", "").strip(),
        "sort_order": sort_order,
        "is_public": 1 if request.form.get("is_public") == "1" else 0,
    }


@bp.route("/")
@login_required
def dashboard():
    db = get_db()
    counts = {row["kind"]: row["total"] for row in db.execute(
        "SELECT kind, COUNT(*) AS total FROM content GROUP BY kind"
    )}
    latest = db.execute("SELECT * FROM content ORDER BY updated_at DESC, id DESC LIMIT 6").fetchall()
    return render_template("admin/dashboard.html", counts=counts, latest=latest,
                           roadmap_count=db.execute("SELECT COUNT(*) FROM roadmap").fetchone()[0])


@bp.route("/content")
@login_required
def content_list():
    rows = get_db().execute("SELECT * FROM content ORDER BY updated_at DESC, id DESC").fetchall()
    return render_template("admin/content_list.html", rows=rows, kinds=CONTENT_KINDS)


@bp.route("/content/new", methods=("GET", "POST"))
@login_required
def content_create():
    if request.method == "POST":
        validate_csrf()
        try:
            item = _content_from_form()
            published_at = _now() if item["status"] == "published" else None
            cursor = get_db().execute(
                "INSERT INTO content (kind,slug,title,summary,body,category,tags,difficulty,status,visibility,featured,published_at) "
                "VALUES (:kind,:slug,:title,:summary,:body,:category,:tags,:difficulty,:status,:visibility,:featured,:published_at)",
                {**item, "published_at": published_at},
            )
            _audit("create", "content", cursor.lastrowid, item["title"])
            get_db().commit()
            flash("??????", "success")
            return redirect(url_for("admin.content_list"))
        except (ValueError, sqlite3.IntegrityError) as error:
            flash("????????????????????" if isinstance(error, sqlite3.IntegrityError) else str(error), "error")
    return render_template("admin/content_form.html", item=None, kinds=CONTENT_KINDS)


@bp.route("/content/<int:item_id>/edit", methods=("GET", "POST"))
@login_required
def content_edit(item_id):
    db = get_db()
    current = db.execute("SELECT * FROM content WHERE id=?", (item_id,)).fetchone()
    if current is None:
        abort(404)
    if request.method == "POST":
        validate_csrf()
        try:
            item = _content_from_form()
            published_at = current["published_at"]
            if item["status"] == "published" and not published_at:
                published_at = _now()
            db.execute(
                "UPDATE content SET kind=:kind,slug=:slug,title=:title,summary=:summary,body=:body,category=:category,"
                "tags=:tags,difficulty=:difficulty,status=:status,visibility=:visibility,featured=:featured,"
                "published_at=:published_at,updated_at=CURRENT_TIMESTAMP WHERE id=:id",
                {**item, "published_at": published_at, "id": item_id},
            )
            _audit("update", "content", item_id, item["title"])
            db.commit()
            flash("??????", "success")
            return redirect(url_for("admin.content_list"))
        except (ValueError, sqlite3.IntegrityError) as error:
            flash("????????????" if isinstance(error, sqlite3.IntegrityError) else str(error), "error")
    return render_template("admin/content_form.html", item=current, kinds=CONTENT_KINDS)


@bp.post("/content/<int:item_id>/delete")
@login_required
def content_delete(item_id):
    validate_csrf()
    db = get_db()
    item = db.execute("SELECT title FROM content WHERE id=?", (item_id,)).fetchone()
    db.execute("DELETE FROM content WHERE id=?", (item_id,))
    _audit("delete", "content", item_id, item["title"] if item else "")
    db.commit()
    flash("??????", "success")
    return redirect(url_for("admin.content_list"))


@bp.route("/roadmap")
@login_required
def roadmap_list():
    rows = get_db().execute("SELECT * FROM roadmap ORDER BY sort_order, id").fetchall()
    return render_template("admin/roadmap_list.html", rows=rows)


@bp.route("/roadmap/new", methods=("GET", "POST"))
@login_required
def roadmap_create():
    if request.method == "POST":
        validate_csrf()
        try:
            item = _roadmap_from_form()
            cursor = get_db().execute(
                "INSERT INTO roadmap (title,goal,status,progress,period,public_note,sort_order,is_public) "
                "VALUES (:title,:goal,:status,:progress,:period,:public_note,:sort_order,:is_public)", item
            )
            _audit("create", "roadmap", cursor.lastrowid, item["title"])
            get_db().commit()
            flash("?????????", "success")
            return redirect(url_for("admin.roadmap_list"))
        except ValueError as error:
            flash(str(error), "error")
    return render_template("admin/roadmap_form.html", item=None)


@bp.route("/roadmap/<int:item_id>/edit", methods=("GET", "POST"))
@login_required
def roadmap_edit(item_id):
    db = get_db()
    current = db.execute("SELECT * FROM roadmap WHERE id=?", (item_id,)).fetchone()
    if current is None:
        abort(404)
    if request.method == "POST":
        validate_csrf()
        try:
            item = _roadmap_from_form()
            db.execute(
                "UPDATE roadmap SET title=:title,goal=:goal,status=:status,progress=:progress,period=:period,"
                "public_note=:public_note,sort_order=:sort_order,is_public=:is_public,updated_at=CURRENT_TIMESTAMP WHERE id=:id",
                {**item, "id": item_id},
            )
            _audit("update", "roadmap", item_id, item["title"])
            db.commit()
            flash("???????", "success")
            return redirect(url_for("admin.roadmap_list"))
        except ValueError as error:
            flash(str(error), "error")
    return render_template("admin/roadmap_form.html", item=current)


@bp.post("/roadmap/<int:item_id>/delete")
@login_required
def roadmap_delete(item_id):
    validate_csrf()
    db = get_db()
    item = db.execute("SELECT title FROM roadmap WHERE id=?", (item_id,)).fetchone()
    db.execute("DELETE FROM roadmap WHERE id=?", (item_id,))
    _audit("delete", "roadmap", item_id, item["title"] if item else "")
    db.commit()
    flash("?????????", "success")
    return redirect(url_for("admin.roadmap_list"))


@bp.route("/settings", methods=("GET", "POST"))
@login_required
def settings():
    if request.method == "POST":
        validate_csrf()
        db = get_db()
        user = db.execute("SELECT * FROM admin_users WHERE id=?", (g.user["id"],)).fetchone()
        current_password = request.form.get("current_password", "")
        new_password = request.form.get("new_password", "")
        if not check_password_hash(user["password_hash"], current_password):
            flash("????????", "error")
        elif len(new_password) < 12:
            flash("??????? 12 ????", "error")
        elif new_password != request.form.get("confirm_password", ""):
            flash("????????????", "error")
        else:
            db.execute("UPDATE admin_users SET password_hash=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                       (generate_password_hash(new_password), g.user["id"]))
            _audit("password_change", "user", g.user["id"], g.user["username"])
            db.commit()
            flash("??????", "success")
            return redirect(url_for("admin.settings"))
    return render_template("admin/settings.html")


def _valid_image(data, mime_type):
    signatures = IMAGE_SIGNATURES.get(mime_type, ())
    if not any(data.startswith(signature) for signature in signatures):
        return False
    if mime_type == "image/webp" and (len(data) < 12 or data[8:12] != b"WEBP"):
        return False
    return True


@bp.route("/media", methods=("GET", "POST"))
@login_required
def media():
    db = get_db()
    if request.method == "POST":
        validate_csrf()
        uploaded = request.files.get("image")
        if not uploaded or not uploaded.filename:
            flash("????????", "error")
        else:
            data = uploaded.read()
            mime_type = uploaded.mimetype
            if not data or len(data) > current_app.config["MAX_CONTENT_LENGTH"] or not _valid_image(data, mime_type):
                flash("??? 8 MB ??? JPEG?PNG ? WebP ???", "error")
            else:
                filename = uuid.uuid4().hex + IMAGE_EXTENSIONS[mime_type]
                target = Path(current_app.config["UPLOAD_FOLDER"]) / filename
                target.write_bytes(data)
                db.execute(
                    "INSERT INTO media (filename,original_name,mime_type,size) VALUES (?,?,?,?)",
                    (filename, uploaded.filename[:255], mime_type, len(data)),
                )
                _audit("upload", "media", db.execute("SELECT last_insert_rowid()").fetchone()[0], uploaded.filename)
                db.commit()
                flash("????????? Markdown ?????", "success")
                return redirect(url_for("admin.media"))
    rows = db.execute("SELECT * FROM media ORDER BY created_at DESC, id DESC").fetchall()
    return render_template("admin/media.html", rows=rows)


@bp.post("/media/<int:item_id>/delete")
@login_required
def media_delete(item_id):
    validate_csrf()
    db = get_db()
    item = db.execute("SELECT * FROM media WHERE id=?", (item_id,)).fetchone()
    if item is None:
        abort(404)
    target = Path(current_app.config["UPLOAD_FOLDER"]) / item["filename"]
    target.unlink(missing_ok=True)
    db.execute("DELETE FROM media WHERE id=?", (item_id,))
    _audit("delete", "media", item_id, item["original_name"])
    db.commit()
    flash("??????", "success")
    return redirect(url_for("admin.media"))


@bp.route("/users", methods=("GET", "POST"))
@owner_required
def users():
    db = get_db()
    if request.method == "POST":
        validate_csrf()
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "publisher")
        if not username or len(username) > 64 or not username.replace("-", "").replace("_", "").isalnum():
            flash("?????????????????????", "error")
        elif len(password) < 12:
            flash("???????? 12 ????", "error")
        elif role not in {"owner", "publisher"}:
            flash("?????", "error")
        else:
            try:
                cursor = db.execute(
                    "INSERT INTO admin_users (username,password_hash,role,enabled) VALUES (?,?,?,1)",
                    (username, generate_password_hash(password), role),
                )
                _audit("create", "user", cursor.lastrowid, f"{username} ({role})")
                db.commit()
                flash("????????????????????", "success")
                return redirect(url_for("admin.users"))
            except sqlite3.IntegrityError:
                flash("????????", "error")
    rows = db.execute(
        "SELECT id,username,role,enabled,created_at,last_login_at FROM admin_users ORDER BY id"
    ).fetchall()
    return render_template("admin/users.html", rows=rows)


@bp.post("/users/<int:user_id>/toggle")
@owner_required
def user_toggle(user_id):
    validate_csrf()
    if user_id == g.user["id"]:
        abort(400, "Cannot disable your own account")
    db = get_db()
    user = db.execute("SELECT username,enabled FROM admin_users WHERE id=?", (user_id,)).fetchone()
    if user is None:
        abort(404)
    enabled = 0 if user["enabled"] else 1
    db.execute("UPDATE admin_users SET enabled=?,updated_at=CURRENT_TIMESTAMP WHERE id=?", (enabled, user_id))
    _audit("enable" if enabled else "disable", "user", user_id, user["username"])
    db.commit()
    flash("????????", "success")
    return redirect(url_for("admin.users"))


@bp.route("/audit")
@owner_required
def audit():
    rows = get_db().execute("SELECT * FROM audit_log ORDER BY created_at DESC,id DESC LIMIT 300").fetchall()
    return render_template("admin/audit.html", rows=rows)
