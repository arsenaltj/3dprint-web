from app.db import get_db
from app.seed import seed_database


def test_seed_is_idempotent_and_creates_admin(app):
    with app.app_context():
        seed_database("owner", "a-very-secure-initial-password")
        seed_database("owner", "a-very-secure-initial-password")
        db = get_db()
        assert db.execute("SELECT COUNT(*) FROM content").fetchone()[0] == 5
        assert db.execute("SELECT COUNT(*) FROM roadmap").fetchone()[0] == 4
        assert db.execute("SELECT username FROM admin_users WHERE id=1").fetchone()[0] == "owner"

