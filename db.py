import sqlite3
from pathlib import Path

import click
from flask import current_app, g
from flask.cli import with_appcontext
from werkzeug.security import generate_password_hash

from security import MAX_PASSWORD_LENGTH, MIN_PASSWORD_LENGTH, valid_new_password

SCHEMA_VERSION = 3


def _db_path():
    return Path(current_app.config["DATA_DIR"]) / "data" / "haski.db"


def get_db():
    if "db" not in g:
        path = _db_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        g.db = sqlite3.connect(path, timeout=10)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
        if g.db.execute("PRAGMA user_version").fetchone()[0] < SCHEMA_VERSION:
            _initialize_schema(g.db)
    return g.db


def _initialize_schema(db):
    with db:
        # A concurrent worker may have finished setup while we waited for the lock.
        db.execute("BEGIN IMMEDIATE")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version >= SCHEMA_VERSION:
            return
        if version < 1:
            columns = {row["name"] for row in db.execute("PRAGMA table_info(applications)")}
            if columns:
                for column in ("consent_at", "consent_version"):
                    if column not in columns:
                        db.execute(f"ALTER TABLE applications ADD COLUMN {column} TEXT")
            else:
                _run_schema(db, "schema.sql")
        if version < 2:
            columns = {row["name"] for row in db.execute("PRAGMA table_info(news)")}
            if "post_url" in columns and "vk_url" not in columns:
                db.execute("ALTER TABLE news RENAME COLUMN post_url TO vk_url")
            elif "vk_url" not in columns:
                db.execute("ALTER TABLE news ADD COLUMN vk_url TEXT NOT NULL DEFAULT ''")
            _run_schema(db, "migrations/002_content.sql")
        if version < 3:
            _run_schema(db, "migrations/003_album_dimensions.sql")
        db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


def _run_schema(db, filename):
    schema = Path(current_app.root_path, filename).read_text(encoding="utf-8")
    # executescript would commit the open transaction before running the schema.
    statement = ""
    for line in schema.splitlines(keepends=True):
        statement += line
        if sqlite3.complete_statement(statement):
            db.execute(statement)
            statement = ""
    if statement.strip():
        raise RuntimeError(f"Незавершённое выражение в {filename}")


def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


@click.command("init-db")
@with_appcontext
def init_db_command():
    """Создаёт или обновляет SQLite без удаления данных."""
    db = get_db()
    db.execute("PRAGMA journal_mode = WAL").fetchone()
    click.echo(f"База данных готова: {_db_path()}")


@click.command("set-admin")
@click.argument("username")
@click.password_option(help="Пароль администратора.")
@with_appcontext
def set_admin_command(username, password):
    """Создаёт администратора или меняет его пароль."""
    username = username.strip().lower()
    if not 3 <= len(username) <= 64:
        raise click.ClickException("Логин должен содержать от 3 до 64 символов.")
    if not valid_new_password(password):
        raise click.ClickException(
            f"Укажите уникальный пароль длиной от {MIN_PASSWORD_LENGTH} до {MAX_PASSWORD_LENGTH} символов."
        )

    password_hash = generate_password_hash(password)
    db = get_db()
    with db:
        db.execute(
            "INSERT INTO admins (username, password_hash, role, display_name) "
            "VALUES (?, ?, 'admin', ?) "
            "ON CONFLICT(username) DO UPDATE SET password_hash = excluded.password_hash, role = 'admin'",
            (username, password_hash, username),
        )
    click.echo(f"У администратора «{username}» установлен пароль.")


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
    app.cli.add_command(set_admin_command)
