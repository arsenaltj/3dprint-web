from flask import Blueprint, abort, current_app, render_template, request, send_from_directory

from .content import render_markdown
from .db import get_db

bp = Blueprint("public", __name__)


def published_content(kind=None, limit=None):
    sql = "SELECT * FROM content WHERE status='published' AND visibility='public'"
    params = []
    if kind:
        sql += " AND kind=?"
        params.append(kind)
    sql += " ORDER BY featured DESC, COALESCE(published_at, updated_at) DESC, id DESC"
    if limit:
        sql += " LIMIT ?"
        params.append(limit)
    return get_db().execute(sql, params).fetchall()


@bp.app_template_filter("markdown")
def markdown_filter(value):
    return render_markdown(value)


@bp.route("/")
def home():
    roadmaps = get_db().execute(
        "SELECT * FROM roadmap WHERE is_public=1 ORDER BY sort_order, id LIMIT 4"
    ).fetchall()
    return render_template("home.html", roadmaps=roadmaps,
                           updates=published_content("update", 3),
                           articles=published_content("article", 3))


@bp.route("/knowledge")
def knowledge():
    category = request.args.get("category", "").strip()
    articles = published_content("article")
    if category:
        articles = [item for item in articles if item["category"] == category]
    categories = get_db().execute(
        "SELECT category, COUNT(*) AS total FROM content "
        "WHERE kind='article' AND status='published' AND visibility='public' "
        "AND category<>'' GROUP BY category ORDER BY category"
    ).fetchall()
    return render_template("knowledge.html", articles=articles, categories=categories,
                           active_category=category)


@bp.route("/knowledge/<slug>")
def article(slug):
    item = get_db().execute(
        "SELECT * FROM content WHERE slug=? AND kind IN ('article','document') "
        "AND status='published' AND visibility='public'", (slug,)
    ).fetchone()
    if item is None:
        abort(404)
    return render_template("article.html", item=item)


@bp.route("/progress")
def progress():
    roadmaps = get_db().execute(
        "SELECT * FROM roadmap WHERE is_public=1 ORDER BY sort_order, id"
    ).fetchall()
    return render_template("progress.html", roadmaps=roadmaps, updates=published_content("update"))


@bp.route("/about")
def about():
    return render_template("about.html")


@bp.route("/healthz")
def health():
    get_db().execute("SELECT 1").fetchone()
    return {"status": "ok", "service": "3dprint.beer"}


@bp.route("/robots.txt")
def robots():
    body = "User-agent: *\nAllow: /\nDisallow: /admin\nSitemap: https://3dprint.beer/sitemap.xml\n"
    return body, 200, {"Content-Type": "text/plain; charset=utf-8"}


@bp.route("/sitemap.xml")
def sitemap():
    urls = ["/", "/knowledge", "/progress", "/about"]
    urls.extend(f"/knowledge/{row['slug']}" for row in published_content()
                if row["kind"] in {"article", "document"})
    body = "".join(f"<url><loc>https://3dprint.beer{path}</loc></url>" for path in urls)
    xml = f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>'
    return xml, 200, {"Content-Type": "application/xml; charset=utf-8"}


@bp.route("/media/<path:filename>")
def media(filename):
    item = get_db().execute("SELECT filename FROM media WHERE filename=?", (filename,)).fetchone()
    if item is None:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], filename, max_age=86400)
