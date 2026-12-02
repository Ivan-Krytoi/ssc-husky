from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

import click
import psycopg
from flask import current_app, g
from flask.cli import with_appcontext
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.rows import dict_row
from werkzeug.security import generate_password_hash

from security import MAX_PASSWORD_LENGTH, MIN_PASSWORD_LENGTH, valid_new_password

MIGRATIONS = (
    (1, "schema.sql"),
    (2, "migrations/002_site_content.sql"),
)


def _connect(conninfo):
    if not conninfo:
        raise RuntimeError("Укажите строку подключения PostgreSQL в HUSKY_DATABASE_URL.")
    return psycopg.connect(conninfo, autocommit=True, connect_timeout=5, row_factory=dict_row)


def get_db():
    if "db" not in g:
        g.db = _connect(current_app.config["DATABASE_URL"])
    return g.db


def init_db():
    db = get_db()
    with db.transaction():
        db.execute("SELECT pg_advisory_xact_lock(hashtext('ssc-husky schema'), hashtext(current_schema()::text))")
        db.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY)")
        applied = {row["version"] for row in db.execute("SELECT version FROM schema_migrations")}
        for version, filename in MIGRATIONS:
            if version not in applied:
                script = Path(current_app.root_path, filename).read_text(encoding="utf-8")
                db.execute(script, prepare=False)
                db.execute("INSERT INTO schema_migrations (version) VALUES (%s)", (version,))


@contextmanager
def temporary_schema(conninfo):
    """Provide an isolated schema for a static build or an integration test."""
    name = f"husky_tmp_{uuid4().hex}"
    with _connect(conninfo) as db:
        db.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(name)))
        try:
            options = conninfo_to_dict(conninfo).get("options", "")
            yield make_conninfo(conninfo, options=f"{options} -c search_path={name}".strip())
        finally:
            db.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(name)))


def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


@click.command("init-db")
@with_appcontext
def init_db_command():
    """Создаёт таблицы и применяет обновления PostgreSQL."""
    init_db()
    click.echo("База PostgreSQL готова.")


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
    get_db().execute(
        "INSERT INTO admins (username, password_hash, role, display_name) "
        "VALUES (%s, %s, 'admin', %s) "
        "ON CONFLICT(username) DO UPDATE SET password_hash = excluded.password_hash, role = 'admin'",
        (username, password_hash, username),
    )
    click.echo(f"У администратора «{username}» установлен пароль.")


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
    app.cli.add_command(set_admin_command)
