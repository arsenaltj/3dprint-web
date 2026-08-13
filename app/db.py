import sqlite3

import click
from flask import current_app, g


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(
            current_app.config["DATABASE"], detect_types=sqlite3.PARSE_DECLTYPES
        )
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
        g.db.execute("PRAGMA journal_mode = WAL")
    return g.db


def close_db(_error=None):
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db():
    connection = get_db()
    with current_app.open_resource("schema.sql") as schema:
        connection.executescript(schema.read().decode("utf-8"))
    migrate_admin_users(connection)


def migrate_admin_users(connection):
    """Upgrade the original single-user table without changing its password hash."""
    columns = {row[1] for row in connection.execute("PRAGMA table_info(admin_users)")}
    if {"role", "enabled", "created_at", "last_login_at"}.issubset(columns):
        return
    # The audit table may have just been created against the legacy table.
    # Recreate it after migration so its foreign key targets the final table.
    connection.execute("DROP TABLE IF EXISTS audit_log")
    connection.execute("ALTER TABLE admin_users RENAME TO admin_users_legacy")
    connection.execute(
        "CREATE TABLE admin_users ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL UNIQUE, "
        "password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'publisher' "
        "CHECK (role IN ('owner','publisher')), enabled INTEGER NOT NULL DEFAULT 1 "
        "CHECK (enabled IN (0,1)), created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, "
        "last_login_at TEXT, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
    )
    connection.execute(
        "INSERT INTO admin_users (id,username,password_hash,role,enabled,updated_at) "
        "SELECT id,username,password_hash,'owner',1,updated_at FROM admin_users_legacy"
    )
    connection.execute("DROP TABLE admin_users_legacy")
    connection.execute(
        "CREATE TABLE audit_log (id INTEGER PRIMARY KEY AUTOINCREMENT, actor_id INTEGER, "
        "actor_username TEXT NOT NULL, action TEXT NOT NULL, object_type TEXT NOT NULL, "
        "object_id TEXT NOT NULL DEFAULT '', summary TEXT NOT NULL DEFAULT '', "
        "ip_address TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, "
        "FOREIGN KEY (actor_id) REFERENCES admin_users(id) ON DELETE SET NULL)"
    )
    connection.execute("CREATE INDEX audit_log_created_idx ON audit_log(created_at DESC, id DESC)")
    connection.commit()


@click.command("init-db")
def init_db_command():
    init_db()
    click.echo("Database initialized.")


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
