import re
from datetime import datetime

from flask import Blueprint, abort, flash, redirect, request, url_for

from db import get_db
from media import DEFAULT_NEWS_IMAGE, remove_image, store_image
from routes.admin import _safe_int, admin_only
from routes.pages import ALBUM_CATS

bp = Blueprint("admin_content", __name__, url_prefix="/admin")
IMAGE_COLUMNS = {"album": "file", "news": "image"}
VK_LINK = re.compile(r"https?://(?:(?:www|m)\.)?(?:vk\.ru|vk\.com|vkvideo\.ru)(?:[/?#][^\s\\]*)?", re.I)


def _dashboard(section):
    return redirect(url_for("admin.dashboard", tab=section), code=303)


def _error(section, message):
    flash(message, "error")
    return _dashboard(section)


def _text(name):
    return request.form.get(name, "").strip()


def _date(value):
    return datetime.strptime(value, "%d.%m.%Y").date().strftime("%d.%m.%Y")


def _lock_record(db, section, item_id):
    if section == "album":
        # Two editors can change the cover even when there is no featured photo yet.
        db.execute("LOCK TABLE album IN SHARE ROW EXCLUSIVE MODE")
    if item_id is None:
        return None
    row = db.execute(f"SELECT * FROM {section} WHERE id = %s FOR UPDATE", (item_id,)).fetchone()
    if row is None:
        abort(404)
    return row


def _save(section, item_id, values, upload=None):
    image_column = IMAGE_COLUMNS.get(section)
    new_image = None
    old_image = None
    if upload:
        try:
            new_image, width, height = store_image(section, upload)
        except ValueError as error:
            return _error(section, str(error))
        values[image_column] = new_image
        if section == "album":
            values.update(width=width, height=height)

    try:
        db = get_db()
        with db.transaction():
            previous = _lock_record(db, section, item_id)
            if previous is not None and image_column in values:
                old_image = previous[image_column]

            if section == "album" and values["featured"]:
                db.execute("UPDATE album SET featured = 0 WHERE featured = 1")
            # Table and column names come from the routes below.
            if item_id is None:
                columns = ", ".join(values)
                placeholders = ", ".join("%s" for _ in values)
                db.execute(f"INSERT INTO {section} ({columns}) VALUES ({placeholders})", tuple(values.values()))
            else:
                assignments = ", ".join(f"{column} = %s" for column in values)
                db.execute(f"UPDATE {section} SET {assignments} WHERE id = %s", (*values.values(), item_id))
    except Exception:
        remove_image(section, new_image)
        raise

    remove_image(section, old_image)
    flash("Запись сохранена.", "ok")
    return _dashboard(section)


@bp.post("/results/add/", defaults={"item_id": None})
@bp.post("/results/<int:item_id>/update/")
@admin_only
def save_result(item_id):
    competition, group = _text("competition"), _text("group_name")
    place = _safe_int(_text("place"))
    if not competition or not group or place < 1:
        return _error("results", "Укажите турнир, команду или группу и место от 1.")
    date = _text("updated_at")
    try:
        date = _date(date) if date else ""
    except ValueError:
        return _error("results", "Введите дату в формате ДД.ММ.ГГГГ.")
    return _save("results", item_id, {
        "competition": competition,
        "group_name": group,
        "place": place,
        "points": _text("points"),
        "note": _text("note"),
        "updated_at": date,
    })


@bp.post("/album/add/", defaults={"item_id": None})
@bp.post("/album/<int:item_id>/update/")
@admin_only
def save_photo(item_id):
    title, category = _text("title"), _text("cat")
    upload = request.files.get("image")
    if not title or category not in dict(ALBUM_CATS):
        return _error("album", "Укажите подпись и выберите категорию фото.")
    if item_id is None and not upload:
        return _error("album", "Выберите файл для загрузки.")
    return _save("album", item_id, {
        "title": title,
        "cat": category,
        "alt": _text("alt") or title,
        "featured": int(request.form.get("featured") == "1"),
        "sort": _safe_int(_text("sort")),
    }, upload)


@bp.post("/news/add/", defaults={"item_id": None})
@bp.post("/news/<int:item_id>/update/")
@admin_only
def save_news(item_id):
    title, category, body = _text("title"), _text("category"), _text("body")
    if not (title and category and body):
        return _error("news", "Заполните заголовок, рубрику и текст новости.")
    try:
        date = _date(_text("date"))
    except ValueError:
        return _error("news", "Введите дату в формате ДД.ММ.ГГГГ.")
    link = _text("vk_url")
    if link and (len(link) > 2048 or not VK_LINK.fullmatch(link)):
        return _error("news", "Укажите ссылку на ВКонтакте или VK Видео.")

    values = {"title": title, "category": category, "body": body, "date": date,
              "vk_url": link, "sort": _safe_int(_text("sort"))}
    if request.form.get("reset_image") == "1":
        values["image"] = DEFAULT_NEWS_IMAGE
    return _save("news", item_id, values, request.files.get("image"))


@bp.post("/<any(results, album, news):section>/<int:item_id>/delete/")
@admin_only
def delete_record(section, item_id):
    db = get_db()
    with db.transaction():
        previous = _lock_record(db, section, item_id)
        db.execute(f"DELETE FROM {section} WHERE id = %s", (item_id,))
    if section in IMAGE_COLUMNS:
        remove_image(section, previous[IMAGE_COLUMNS[section]])
    flash("Запись удалена.", "ok")
    return _dashboard(section)
