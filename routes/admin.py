# ============================================================
# Панель управления расписанием и правами доступа ССК «Хаски»
# Доступна администратору (role='admin') и редакторам (role='editor'),
# которым администратор выдал учётную запись.
# ============================================================
import functools
import hmac
import os
from datetime import datetime
from pathlib import Path
from tempfile import mkstemp

from flask import (
    Blueprint,
    abort,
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
from media import DEFAULT_NEWS_IMAGE, image_url
from routes.forms import CONSENT_VERSIONS
from routes.pages import ALBUM_CATS, LEADER_PHOTO_EXTS, RESULTS_ORDER, _leader_upload_dir, _resolve_leader_photo
from security import MAX_PASSWORD_LENGTH, MIN_PASSWORD_LENGTH, OLD_DEMO_PASSWORDS, valid_new_password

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

APPLICATIONS_PER_PAGE = 50
SCHEDULE_TABS = ("trainings", "events", "leaders")
ADMIN_TABS = ("results", "album", "news", "applications", "access")


def _session_signature(password_hash):
    key = current_app.secret_key
    if isinstance(key, str):
        key = key.encode()
    return hmac.digest(key, password_hash.encode(), "sha256").hex()


def _current_admin():
    admin_id = session.get("admin_id")
    if not admin_id:
        return None
    row = get_db().execute(
        "SELECT id, username, role, display_name, password_hash FROM admins WHERE id = %s",
        (admin_id,),
    ).fetchone()
    if row is None or not hmac.compare_digest(
        session.get("admin_auth", ""), _session_signature(row["password_hash"])
    ):
        session.clear()
        return None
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
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def _safe_int(val, default=0):
    try:
        value = int(val)
        return value if -(2**63) <= value < 2**63 else default
    except (TypeError, ValueError):
        return default


@bp.route("/", methods=["GET"])
def dashboard():
    if current_app.config["STATIC_EXPORT"]:
        return render_template("admin.html")

    user = _current_admin()
    active_tab = request.args.get("tab", "trainings")
    if user is None:
        return render_template("admin.html", current_user=None, active_tab=active_tab)
    if active_tab in ADMIN_TABS and user["role"] != "admin":
        abort(403)
    if active_tab not in SCHEDULE_TABS + ADMIN_TABS:
        abort(404)

    db = get_db()
    content = {}
    if active_tab == "trainings":
        content["trainings"] = db.execute("SELECT * FROM trainings ORDER BY sort, id").fetchall()
        content["disciplines"] = db.execute("SELECT * FROM disciplines ORDER BY sort, id").fetchall()
    elif active_tab == "events":
        content["events"] = db.execute("SELECT * FROM events ORDER BY sort, id").fetchall()
    elif active_tab == "leaders":
        content["leaders"] = [
            dict(row, photo_url=_resolve_leader_photo(row))
            for row in db.execute("SELECT * FROM leaders ORDER BY sort, id")
        ]
    elif active_tab == "results":
        content["entries"] = db.execute(f"SELECT * FROM results ORDER BY {RESULTS_ORDER}").fetchall()
    elif active_tab == "album":
        content["entries"] = [
            dict(row, image_url=image_url("album", row["file"]))
            for row in db.execute("SELECT * FROM album ORDER BY sort, id")
        ]
        content["categories"] = ALBUM_CATS
    elif active_tab == "news":
        content["entries"] = [
            dict(row, image_url=image_url("news", row["image"] or DEFAULT_NEWS_IMAGE))
            for row in db.execute("SELECT * FROM news ORDER BY sort, id DESC")
        ]
    elif active_tab == "applications":
        total = db.execute("SELECT count(*) AS total FROM applications").fetchone()["total"]
        pages = max(1, (total + APPLICATIONS_PER_PAGE - 1) // APPLICATIONS_PER_PAGE)
        page = min(max(request.args.get("page", 1, type=int), 1), pages)
        content.update(
            applications=db.execute(
                "SELECT id, name, group_name, discipline, contact, consent_version, "
                "created_at AT TIME ZONE 'UTC' AS created_at, consent_at AT TIME ZONE 'UTC' AS consent_at "
                "FROM applications ORDER BY id DESC LIMIT %s OFFSET %s",
                (APPLICATIONS_PER_PAGE, (page - 1) * APPLICATIONS_PER_PAGE),
            ).fetchall(),
            application_total=total,
            page=page,
            pages=pages,
            consent_versions=CONSENT_VERSIONS,
        )
    else:
        content["users"] = db.execute(
            "SELECT id, username, role, display_name FROM admins ORDER BY id"
        ).fetchall()

    return render_template(
        "admin.html",
        current_user=user,
        days=DAYS_OF_WEEK,
        active_tab=active_tab,
        min_password_length=MIN_PASSWORD_LENGTH,
        max_password_length=MAX_PASSWORD_LENGTH,
        **content,
    )


@bp.route("/login/", methods=["POST"])
def login():
    username = request.form.get("username", "").strip().lower()
    password = request.form.get("password", "")
    db = get_db()
    user = db.execute(
        "SELECT * FROM admins WHERE username = %s", (username,)
    ).fetchone()

    if (
        user and len(password) <= MAX_PASSWORD_LENGTH
        and password not in OLD_DEMO_PASSWORDS
        and check_password_hash(user["password_hash"], password)
    ):
        session.clear()
        session["admin_id"] = user["id"]
        session["admin_auth"] = _session_signature(user["password_hash"])
        flash(f"Добро пожаловать, {user['display_name'] or user['username']}!", "ok")
        tab = request.form.get("tab")
        if tab in SCHEDULE_TABS or (tab in ADMIN_TABS and user["role"] == "admin"):
            return redirect(url_for("admin.dashboard", tab=tab))
        return redirect(url_for("admin.dashboard"))

    flash("Неверный логин или пароль.", "error")
    return redirect(url_for("admin.dashboard", tab=request.form.get("tab") or "trainings"))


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

    if day_of_week not in DAYS_OF_WEEK or not (time_slot and discipline and place):
        flash("Заполните день недели, время, дисциплину и место проведения.", "error")
        return redirect(url_for("admin.dashboard", tab="trainings"))

    db = get_db()
    db.execute(
        "INSERT INTO trainings (day_of_week, time_slot, discipline, place, coach, note, sort)"
        " VALUES (%s, %s, %s, %s, %s, %s, %s)",
        (day_of_week, time_slot, discipline, place, coach, note, sort),
    )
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

    if day_of_week not in DAYS_OF_WEEK or not (time_slot and discipline and place):
        flash("Укажите день недели, время, дисциплину и место проведения.", "error")
        return redirect(url_for("admin.dashboard", tab="trainings"))

    db = get_db()
    db.execute(
        "UPDATE trainings SET day_of_week=%s, time_slot=%s, discipline=%s, place=%s, coach=%s, note=%s, sort=%s"
        " WHERE id=%s",
        (day_of_week, time_slot, discipline, place, coach, note, sort, item_id),
    )
    flash("Строка расписания сохранена.", "ok")
    return redirect(url_for("admin.dashboard", tab="trainings"))


@bp.route("/trainings/<int:item_id>/delete/", methods=["POST"])
@editor_required
def delete_training(item_id):
    db = get_db()
    db.execute("DELETE FROM trainings WHERE id = %s", (item_id,))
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
        "UPDATE disciplines SET schedule_note = %s, badge = %s WHERE id = %s",
        (schedule_note, badge, item_id),
    )
    flash("Пометка расписания в карточке дисциплины обновлена.", "ok")
    return redirect(url_for("admin.dashboard", tab="trainings"))


# ---------- События и турниры календаря ----------

def _event_date():
    date = request.form.get("event_date", "").strip()
    return datetime.strptime(date, "%d.%m.%Y").date().strftime("%d.%m.%Y") if date else None


@bp.route("/events/add/", methods=["POST"])
@editor_required
def add_event():
    title = request.form.get("title", "").strip()
    discipline = request.form.get("discipline", "").strip()
    try:
        event_date = _event_date()
    except ValueError:
        flash("Введите дату в формате ДД.ММ.ГГГГ.", "error")
        return redirect(url_for("admin.dashboard", tab="events"))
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
        " VALUES (%s, %s, %s, %s, %s, %s, %s)",
        (title, discipline, event_date, place, status, result, sort),
    )
    flash("Событие добавлено в календарь.", "ok")
    return redirect(url_for("admin.dashboard", tab="events"))


@bp.route("/events/<int:item_id>/update/", methods=["POST"])
@editor_required
def update_event(item_id):
    title = request.form.get("title", "").strip()
    discipline = request.form.get("discipline", "").strip()
    try:
        event_date = _event_date()
    except ValueError:
        flash("Введите дату в формате ДД.ММ.ГГГГ.", "error")
        return redirect(url_for("admin.dashboard", tab="events"))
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
        "UPDATE events SET title=%s, discipline=%s, event_date=%s, place=%s, status=%s, result=%s, sort=%s"
        " WHERE id=%s",
        (title, discipline, event_date, place, status, result, sort, item_id),
    )
    flash("Событие календаря обновлено.", "ok")
    return redirect(url_for("admin.dashboard", tab="events"))


@bp.route("/events/<int:item_id>/delete/", methods=["POST"])
@editor_required
def delete_event(item_id):
    db = get_db()
    db.execute("DELETE FROM events WHERE id = %s", (item_id,))
    flash("Событие удалено из календаря.", "ok")
    return redirect(url_for("admin.dashboard", tab="events"))


# ---------- Руководство клуба (фотографии и должности) ----------

@bp.route("/leaders/<int:item_id>/update/", methods=["POST"])
@editor_required
def update_leader(item_id):
    db = get_db()
    row = db.execute("SELECT * FROM leaders WHERE id = %s", (item_id,)).fetchone()
    if row is None:
        flash("Карточка руководителя не найдена.", "error")
        return redirect(url_for("admin.dashboard", tab="leaders"))

    name = request.form.get("name", "").strip() or row["name"]
    role_text = request.form.get("role", "").strip() or row["role"]
    photo_value = request.form.get("photo", "").strip()

    uploaded = request.files.get("photo_file")
    if uploaded and uploaded.filename:
        ext = Path(uploaded.filename).suffix.lower()
        if ext not in LEADER_PHOTO_EXTS:
            flash("Поддерживаются форматы фото: JPG, PNG, WEBP.", "error")
            return redirect(url_for("admin.dashboard", tab="leaders"))
        leaders_dir = _leader_upload_dir()
        leaders_dir.mkdir(parents=True, exist_ok=True)
        fname = f"{row['slug']}{ext}"
        fd, temp_path = mkstemp(dir=leaders_dir)
        try:
            with os.fdopen(fd, "wb") as temp:
                uploaded.save(temp)
            os.replace(temp_path, leaders_dir / fname)
        finally:
            Path(temp_path).unlink(missing_ok=True)
        photo_value = fname

    db.execute(
        "UPDATE leaders SET name = %s, role = %s, photo = %s WHERE id = %s",
        (name, role_text, photo_value, item_id),
    )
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

    if not 3 <= len(username) <= 64 or not valid_new_password(password):
        flash(
            f"Логин должен содержать от 3 до 64 символов, пароль — от {MIN_PASSWORD_LENGTH} до "
            f"{MAX_PASSWORD_LENGTH} символов. Используйте уникальный пароль.",
            "error",
        )
        return redirect(url_for("admin.dashboard", tab="access"))

    db = get_db()
    password_hash = generate_password_hash(password)
    cursor = db.execute(
        "INSERT INTO admins (username, password_hash, role, display_name) VALUES (%s, %s, %s, %s) "
        "ON CONFLICT(username) DO NOTHING",
        (username, password_hash, role, display_name or username),
    )
    if not cursor.rowcount:
        flash("Пользователь с таким логином уже существует.", "error")
        return redirect(url_for("admin.dashboard", tab="access"))

    flash(f"Доступ для «{username}» успешно создан.", "ok")
    return redirect(url_for("admin.dashboard", tab="access"))


@bp.route("/users/<int:user_id>/password/", methods=["POST"])
@admin_only
def reset_user_password(user_id):
    password = request.form.get("password", "")
    if not valid_new_password(password):
        flash(
            f"Укажите уникальный пароль длиной от {MIN_PASSWORD_LENGTH} до {MAX_PASSWORD_LENGTH} символов.",
            "error",
        )
        return redirect(url_for("admin.dashboard", tab="access"))

    db = get_db()
    db.execute(
        "UPDATE admins SET password_hash = %s WHERE id = %s",
        (generate_password_hash(password), user_id),
    )
    flash("Пароль пользователя обновлён.", "ok")
    return redirect(url_for("admin.dashboard", tab="access"))


@bp.route("/users/<int:user_id>/delete/", methods=["POST"])
@admin_only
def delete_user(user_id):
    if user_id == session.get("admin_id"):
        flash("Нельзя удалить собственную активную учётную запись.", "error")
        return redirect(url_for("admin.dashboard", tab="access"))

    db = get_db()
    db.execute("DELETE FROM admins WHERE id = %s", (user_id,))
    flash("Доступ пользователя отозван.", "ok")
    return redirect(url_for("admin.dashboard", tab="access"))
