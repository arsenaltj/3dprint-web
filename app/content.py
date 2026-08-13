import re

import bleach
import markdown
from markupsafe import Markup


ALLOWED_TAGS = {
    "a", "blockquote", "br", "code", "del", "em", "h1", "h2", "h3",
    "h4", "hr", "img", "li", "ol", "p", "pre", "strong", "table", "tbody",
    "td", "th", "thead", "tr", "ul",
}
ALLOWED_ATTRIBUTES = {"a": ["href", "title", "rel"], "img": ["src", "alt", "title"]}


def render_markdown(source):
    raw = markdown.markdown(source or "", extensions=["extra", "sane_lists"], output_format="html")
    clean = bleach.clean(raw, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRIBUTES,
                         protocols={"http", "https", "mailto"}, strip=True)
    clean = bleach.linkify(clean, callbacks=[bleach.callbacks.nofollow])
    return Markup(clean)


def normalize_slug(value):
    slug = re.sub(r"[^a-z0-9-]+", "-", (value or "").strip().lower())
    return re.sub(r"-{2,}", "-", slug).strip("-")
