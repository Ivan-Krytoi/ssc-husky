# ============================================================
# Панель управления расписанием и правами доступа ССК «Хаски»
# Доступна администратору (role='admin') и редакторам (role='editor'),
# которым администратор выдал учётную запись.
# ============================================================
import functools
import os
from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_db
from routes.pages import _resolve_leader_photo

bp = Blueprint("admin", __name__, url_prefix="/admin")

DAYS_OF_WEEK = [
    "Понедельник",
    "Вторник",
    "Среда",
    "Четверг",
    "Пятница",
    "Суббота",
    "Воскресенье",
]

ALLOWED_PHOTO_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def _current_admin():
    admin_id = session.get("admin_id")
    if not admin_id:
        return None
    row = get_db().execute(
        "SELECT id, username, role, display_name FROM admins WHERE id = ?",
        (admin_id,),
    ).fetchone()
    if row is None:
        session.clear()
    return row


def editor_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        user = _current_admin()
        if user is None:
            flash("Войдите в аккаунт администратора или редактора.", "error")
            return redirect(url_for("admin.dashboard"))
        return view(*args, **kwargs)
    return wrapped


def admin_only(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        user = _current_admin()
        if user is None or user["role"] != "admin":
            flash("Управление доступом доступно только главному администратору.", "error")
            return redirect(url_for("admin.dashboard", tab="access"))
        return view(*args, **kwargs)
    return wrapped


def _safe_int(val, default=0):
    try:
        return int(val)
    except (TypeError, ValueError):
        return default


@bp.route("/", methods=["GET"])
def dashboard():
    user = _current_admin()
    active_tab = request.args.get("tab", "trainings")
    if user is None:
        return render_template("admin.html", current_user=None, days=DAYS_OF_WEEK, active_tab=active_tab)

    db = get_db()
    trainings = db.execute("SELECT * FROM trainings ORDER BY sort, id").fetchall()
    events = db.execute("SELECT * FROM events ORDER BY sort, id").fetchall()
    disciplines = db.execute("SELECT * FROM disciplines ORDER BY sort, id").fetchall()
    leader_rows = db.execute("SELECT * FROM leaders ORDER BY sort, id").fetchall()
    leaders = []
    for r in leader_rows:
        d = dict(r)
        d["photo_url"] = _resolve_leader_photo(r)
        leaders.append(d)

    applications = db.execute(
        "SELECT * FROM applications ORDER BY id DESC LIMIT 50"
    ).fetchall()
    users = []
    if user["role"] == "admin":
        users = db.execute(
            "SELECT id, username, role, display_name FROM admins ORDER BY id"
        ).fetchall()

    return render_template(
        "admin.html",
        current_user=user,
        trainings=trainings,
        events=events,
        disciplines=disciplines,
        leaders=leaders,
        applications=applications,
        users=users,
        days=DAYS_OF_WEEK,
        active_tab=active_tab,
    )


@bp.route("/login/", methods=["POST"])
def login():
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    db = get_db()
    user = db.execute(
        "SELECT * FROM admins WHERE username = ?", (username,)
    ).fetchone()

    if user and check_password_hash(user["password_hash"], password):
        session.clear()
        session["admin_id"] = user["id"]
        session["admin_username"] = user["username"]
        session["admin_role"] = user["role"]
        session["admin_name"] = user["display_name"] or user["username"]
        flash(f"Добро пожаловать, {session['admin_name']}!", "ok")
        return redirect(url_for("admin.dashboard"))

    flash("Неверный логин или пароль.", "error")
    return redirect(url_for("admin.dashboard"))


@bp.route("/logout/", methods=["POST"])
def logout():
    session.clear()
    flash("Вы вышли из панели управления.", "ok")
    return redirect(url_for("admin.dashboard"))


# ---------- Еженедельное расписание тренировок ----------

@bp.route("/trainings/add/", methods=["POST"])
@editor_required
def add_training():
    day_of_week = request.form.get("day_of_week", "").strip()
    time_slot = request.form.get("time_slot", "").strip()
    discipline = request.form.get("discipline", "").strip()
    place = request.form.get("place", "").strip()
    coach = request.form.get("coach", "").strip()
    note = request.form.get("note", "").strip()
    sort = _safe_int(request.form.get("sort"), 10)

    if not (day_of_week and time_slot and discipline and place):
        flash("Заполните день недели, время, дисциплину и место проведения.", "error")
        return redirect(url_for("admin.dashboard", tab="trainings"))

    db = get_db()
    db.execute(
        "INSERT INTO trainings (day_of_week, time_slot, discipline, place, coach, note, sort)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (day_of_week, time_slot, discipline, place, coach, note, sort),
    )
    db.commit()
    flash("Тренировка добавлена в расписание.", "ok")
    return redirect(url_for("admin.dashboard", tab="trainings"))


@bp.route("/trainings/<int:item_id>/update/", methods=["POST"])
@editor_required
def update_training(item_id):
    day_of_week = request.form.get("day_of_week", "").strip()
    time_slot = request.form.get("time_slot", "").strip()
    discipline = request.form.get("discipline", "").strip()
    place = request.form.get("place", "").strip()
    coach = request.form.get("coach", "").strip()
    note = request.form.get("note", "").strip()
    sort = _safe_int(request.form.get("sort"), 0)

    if not (day_of_week and time_slot and discipline and place):
        flash("День недели, время, дисциплина и место не могут быть пустыми.", "error")
        return redirect(url_for("admin.dashboard", tab="trainings"))

    db = get_db()
    db.execute(
        "UPDATE trainings SET day_of_week=?, time_slot=?, discipline=?, place=?, coach=?, note=?, sort=?"
        " WHERE id=?",
        (day_of_week, time_slot, discipline, place, coach, note, sort, item_id),
    )
    db.commit()
    flash("Строка расписания сохранена.", "ok")
    return redirect(url_for("admin.dashboard", tab="trainings"))


@bp.route("/trainings/<int:item_id>/delete/", methods=["POST"])
@editor_required
def delete_training(item_id):
    db = get_db()
    db.execute("DELETE FROM trainings WHERE id = ?", (item_id,))
    db.commit()
    flash("Тренировка удалена из расписания.", "ok")
    return redirect(url_for("admin.dashboard", tab="trainings"))


# ---------- Краткое расписание в карточках дисциплин ----------

@bp.route("/disciplines/<int:item_id>/update/", methods=["POST"])
@editor_required
def update_discipline(item_id):
    schedule_note = request.form.get("schedule_note", "").strip()
    badge = request.form.get("badge", "").strip()
    db = get_db()
    db.execute(
        "UPDATE disciplines SET schedule_note = ?, badge = ? WHERE id = ?",
        (schedule_note, badge, item_id),
    )
    db.commit()
    flash("Пометка расписания в карточке дисциплины обновлена.", "ok")
    return redirect(url_for("admin.dashboard", tab="trainings"))


# ---------- События и турниры календаря ----------

@bp.route("/events/add/", methods=["POST"])
@editor_required
def add_event():
    title = request.form.get("title", "").strip()
    discipline = request.form.get("discipline", "").strip()
    event_date = request.form.get("event_date", "").strip() or None
    place = request.form.get("place", "").strip() or None
    status = request.form.get("status", "soon").strip()
    if status not in ("done", "soon", "tbd"):
        status = "soon"
    result = request.form.get("result", "").strip() or None
    sort = _safe_int(request.form.get("sort"), 10)

    if not (title and discipline):
        flash("Укажите название события и дисциплину.", "error")
        return redirect(url_for("admin.dashboard", tab="events"))

    db = get_db()
    db.execute(
        "INSERT INTO events (title, discipline, event_date, place, status, result, sort)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (title, discipline, event_date, place, status, result, sort),
    )
    db.commit()
    flash("Событие добавлено в календарь.", "ok")
    return redirect(url_for("admin.dashboard", tab="events"))


@bp.route("/events/<int:item_id>/update/", methods=["POST"])
@editor_required
def update_event(item_id):
    title = request.form.get("title", "").strip()
    discipline = request.form.get("discipline", "").strip()
    event_date = request.form.get("event_date", "").strip() or None
    place = request.form.get("place", "").strip() or None
    status = request.form.get("status", "soon").strip()
    if status not in ("done", "soon", "tbd"):
        status = "soon"
    result = request.form.get("result", "").strip() or None
    sort = _safe_int(request.form.get("sort"), 0)

    if not (title and discipline):
        flash("Название события и дисциплина обязательны.", "error")
        return redirect(url_for("admin.dashboard", tab="events"))

    db = get_db()
    db.execute(
        "UPDATE events SET title=?, discipline=?, event_date=?, place=?, status=?, result=?, sort=?"
        " WHERE id=?",
        (title, discipline, event_date, place, status, result, sort, item_id),
    )
    db.commit()
    flash("Событие календаря обновлено.", "ok")
    return redirect(url_for("admin.dashboard", tab="events"))


@bp.route("/events/<int:item_id>/delete/", methods=["POST"])
@editor_required
def delete_event(item_id):
    db = get_db()
    db.execute("DELETE FROM events WHERE id = ?", (item_id,))
    db.commit()
    flash("Событие удалено из календаря.", "ok")
    return redirect(url_for("admin.dashboard", tab="events"))


# ---------- Руководство клуба (фотографии и должности) ----------

@bp.route("/leaders/<int:item_id>/update/", methods=["POST"])
@editor_required
def update_leader(item_id):
    db = get_db()
    row = db.execute("SELECT * FROM leaders WHERE id = ?", (item_id,)).fetchone()
    if row is None:
        flash("Карточка руководителя не найдена.", "error")
        return redirect(url_for("admin.dashboard", tab="leaders"))

    name = request.form.get("name", "").strip() or row["name"]
    role_text = request.form.get("role", "").strip() or row["role"]
    photo_value = request.form.get("photo", "").strip()

    uploaded = request.files.get("photo_file")
    if uploaded and uploaded.filename:
        ext = os.path.splitext(uploaded.filename)[1].lower()
        if ext not in ALLOWED_PHOTO_EXTS:
            flash("Поддерживаются форматы фото: JPG, PNG, WEBP.", "error")
            return redirect(url_for("admin.dashboard", tab="leaders"))
        leaders_dir = os.path.join(current_app.root_path, "static", "assets", "leaders")
        os.makedirs(leaders_dir, exist_ok=True)
        fname = f"{row['slug']}{ext}"
        uploaded.save(os.path.join(leaders_dir, fname))
        photo_value = fname

    db.execute(
        "UPDATE leaders SET name = ?, role = ?, photo = ? WHERE id = ?",
        (name, role_text, photo_value, item_id),
    )
    db.commit()
    flash("Карточка руководителя обновлена.", "ok")
    return redirect(url_for("admin.dashboard", tab="leaders"))


# ---------- Управление пользователями с доступом ----------

@bp.route("/users/add/", methods=["POST"])
@admin_only
def add_user():
    username = request.form.get("username", "").strip().lower()
    display_name = request.form.get("display_name", "").strip()
    password = request.form.get("password", "")
    role = request.form.get("role", "editor").strip()
    if role not in ("admin", "editor"):
        role = "editor"

    if len(username) < 3 or len(password) < 6:
        flash("Логин — минимум 3 символа, пароль — минимум 6 символов.", "error")
        return redirect(url_for("admin.dashboard", tab="access"))

    db = get_db()
    exists = db.execute("SELECT id FROM admins WHERE username = ?", (username,)).fetchone()
    if exists:
        flash("Пользователь с таким логином уже существует.", "error")
        return redirect(url_for("admin.dashboard", tab="access"))

    db.execute(
        "INSERT INTO admins (username, password_hash, role, display_name) VALUES (?, ?, ?, ?)",
        (username, generate_password_hash(password), role, display_name or username),
    )
    db.commit()
    flash(f"Доступ для «{username}» успешно создан.", "ok")
    return redirect(url_for("admin.dashboard", tab="access"))


@bp.route("/users/<int:user_id>/password/", methods=["POST"])
@admin_only
def reset_user_password(user_id):
    password = request.form.get("password", "")
    if len(password) < 6:
        flash("Новый пароль должен содержать минимум 6 символов.", "error")
        return redirect(url_for("admin.dashboard", tab="access"))

    db = get_db()
    db.execute(
        "UPDATE admins SET password_hash = ? WHERE id = ?",
        (generate_password_hash(password), user_id),
    )
    db.commit()
    flash("Пароль пользователя обновлён.", "ok")
    return redirect(url_for("admin.dashboard", tab="access"))


@bp.route("/users/<int:user_id>/delete/", methods=["POST"])
@admin_only
def delete_user(user_id):
    if user_id == session.get("admin_id"):
        flash("Нельзя удалить собственную активную учётную запись.", "error")
        return redirect(url_for("admin.dashboard", tab="access"))

    db = get_db()
    db.execute("DELETE FROM admins WHERE id = ?", (user_id,))
    db.commit()
    flash("Доступ пользователя отозван.", "ok")
    return redirect(url_for("admin.dashboard", tab="access"))
