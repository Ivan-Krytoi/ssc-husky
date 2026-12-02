# ============================================================
# ССК «ХАСКИ» — работа с SQLite
# Правила конкурса §3.3: схема в schema.sql, доступ жюри
# (копия БД + инструкция в README, команда flask init-db).
# ============================================================
import os
import sqlite3
import click

from flask import current_app, g
from werkzeug.security import generate_password_hash

DATABASE = "data/haski.db"


def get_db():
    """Подключение «на запрос»: в g, чтобы переиспользовать."""
    if "db" not in g:
        path = os.path.join(current_app.instance_path, DATABASE)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        need_init = not os.path.exists(path)
        g.db = sqlite3.connect(
            path,
            timeout=5.0,
            detect_types=sqlite3.PARSE_DECLTYPES,
        )
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
        g.db.execute("PRAGMA busy_timeout = 5000")
        try:
            g.db.execute("PRAGMA journal_mode = WAL")
        except sqlite3.OperationalError:
            pass
        if need_init:
            _seed_db(g.db, current_app.root_path)
    return g.db


def _seed_db(db, root_path):
    with open(os.path.join(root_path, "schema.sql"), "rb") as f:
        db.executescript(f.read().decode("utf-8"))
    db.execute(
        "INSERT INTO admins (username, password_hash, role, display_name)"
        " VALUES (?, ?, ?, ?)",
        ("admin", generate_password_hash("haski-demo-2026"), "admin", "Главный администратор"),
    )
    db.execute(
        "INSERT INTO admins (username, password_hash, role, display_name)"
        " VALUES (?, ?, ?, ?)",
        ("editor", generate_password_hash("haski-editor-2026"), "editor", "Редактор расписания"),
    )
    db.commit()


def close_db(e=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Создаёт БД из schema.sql + учётные записи админа и редактора."""
    app = current_app._get_current_object()
    path = os.path.join(app.instance_path, DATABASE)
    os.makedirs(os.path.dirname(path), exist_ok=True)

    db = get_db()
    _seed_db(db, app.root_path)
    click.echo(f"БД инициализирована: {path}")


@click.command("init-db")
def init_db_command():
    """CLI: flask init-db — заново создаёт haski.db из schema.sql."""
    init_db()


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
