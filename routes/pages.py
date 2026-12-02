# ============================================================
# Публичные страницы ССК «Хаски»
# Главная — «Пролёт карточек» (3D-карточки летят снизу вверх,
# клик по карточке ведёт в соответствующий раздел сайта).
# ============================================================
import os
from pathlib import Path
from urllib.parse import quote

from flask import Blueprint, abort, current_app, render_template, send_from_directory, session, url_for

from db import get_db
from media import DEFAULT_NEWS_IMAGE, image_url, send_uploaded_image

bp = Blueprint("pages", __name__)
LEADER_PHOTO_EXTS = (".jpg", ".jpeg", ".png", ".webp")
RESULTS_ORDER = ("substr(updated_at, 7, 4) DESC, substr(updated_at, 4, 2) DESC, "
                 "substr(updated_at, 1, 2) DESC, place, id DESC")


def _q(sql, *args):
    return get_db().execute(sql, args).fetchall()


def _leader_upload_dir():
    return Path(current_app.config["DATA_DIR"]) / "leaders"


@bp.get("/media/leaders/<filename>")
def leader_photo(filename):
    if Path(filename).suffix.lower() not in LEADER_PHOTO_EXTS:
        abort(404)
    return send_from_directory(_leader_upload_dir(), filename)


@bp.get("/media/<collection>/<filename>")
def uploaded_image(collection, filename):
    return send_uploaded_image(collection, filename)


def _resolve_leader_photo(row):
    """Возвращает готовый URL фотографии руководителя (из БД или папки static/assets/leaders)."""
    photo = (row["photo"] or "").strip()
    if photo:
        if photo.startswith(("http://", "https://", "/")):
            return photo
        if (_leader_upload_dir() / photo).is_file():
            return url_for("pages.leader_photo", filename=photo)
        return url_for("static", filename=f"assets/leaders/{photo}")

    slug = row["slug"]
    leaders_dir = os.path.join(current_app.root_path, "static", "assets", "leaders")
    for ext in LEADER_PHOTO_EXTS:
        fname = f"{slug}{ext}"
        if os.path.isfile(os.path.join(leaders_dir, fname)):
            return url_for("static", filename=f"assets/leaders/{fname}")
    return ""


@bp.route("/")
def index():
    disciplines = _q("SELECT * FROM disciplines ORDER BY sort, id")
    events = _q(
        "SELECT * FROM events"
        " WHERE status IN ('done','soon','tbd') ORDER BY sort LIMIT 4"
    )
    medals = _q(
        f"SELECT * FROM results ORDER BY {RESULTS_ORDER} LIMIT 3"
    )
    news = _q("SELECT * FROM news ORDER BY sort, id DESC LIMIT 3")
    stats = _q("SELECT * FROM stats ORDER BY key")
    return render_template(
        "index.html",
        disciplines=disciplines,
        events=events,
        medals=medals,
        news_list=news,
        stats=stats,
    )


@bp.route("/about/")
def about():
    medals = _q(f"SELECT * FROM results WHERE place BETWEEN 1 AND 3 ORDER BY {RESULTS_ORDER}")
    leader_rows = _q("SELECT * FROM leaders ORDER BY sort, id")
    leaders = []
    for r in leader_rows:
        item = dict(r)
        item["photo_url"] = _resolve_leader_photo(r)
        leaders.append(item)
    partners = _q("SELECT name FROM partners ORDER BY sort, id")
    return render_template("about.html", medals=medals, leaders=leaders, partners=partners)


@bp.route("/partners/")
def partners():
    partners_list = _q("SELECT * FROM partners ORDER BY sort, id")
    return render_template("partners.html", partners=partners_list)


@bp.route("/sport/")
def sport():
    disciplines = _q("SELECT * FROM disciplines ORDER BY sort, id")
    return render_template("sport.html", disciplines=disciplines)


YANDEX_HOUSE_113A = (
    "https://yandex.ru/maps/56/chelyabinsk/house/komsomolskiy_prospekt_113a/"
    "YkgYdA9lSkAOQFtvfX15dXlgZQ==/?ll=61.285359%2C55.184531&z=17"
)
YANDEX_HOUSE_92 = (
    "https://yandex.ru/maps/56/chelyabinsk/?mode=search&text="
    + quote("Челябинск, Комсомольский проспект, 92")
    + "&ll=61.294855%2C55.192805&z=17"
)


def _resolve_map_url(place: str) -> str:
    """Формирует прямую ссылку на карточку выбранного здания в Яндекс Картах."""
    raw = (place or "").strip()
    low = raw.lower()
    if not raw or raw == "—" or "юуту" in low or "113" in low:
        return YANDEX_HOUSE_113A
    if "лыжн" in low or "стадион" in low:
        return YANDEX_HOUSE_92
    query = raw if "челябинск" in low else f"Челябинск, {raw}"
    return f"https://yandex.ru/maps/56/chelyabinsk/?mode=search&text={quote(query)}&z=17"


@bp.route("/schedule/")
def schedule():
    training_rows = _q("SELECT * FROM trainings ORDER BY sort, id")
    trainings = []
    for r in training_rows:
        item = dict(r)
        item["map_url"] = _resolve_map_url(r["place"])
        trainings.append(item)
    events = _q("SELECT * FROM events ORDER BY event_date IS NULL, sort, id")
    disciplines = sorted({t["discipline"] for t in trainings if t["discipline"]})
    is_editor = bool(session.get("admin_id"))
    return render_template(
        "schedule.html",
        trainings=trainings,
        events=events,
        training_disciplines=disciplines,
        is_editor=is_editor,
    )


@bp.route("/results/")
def results():
    medals = _q(f"SELECT * FROM results ORDER BY {RESULTS_ORDER}")
    stats = _q("SELECT * FROM stats ORDER BY key")
    return render_template("results.html", medals=medals, stats=stats)


@bp.route("/news/")
def news():
    news_list = [
        dict(row, image_url=image_url("news", row["image"] or DEFAULT_NEWS_IMAGE))
        for row in _q("SELECT * FROM news ORDER BY sort, id DESC")
    ]
    return render_template("news.html", news_list=news_list)


# ============================================================
# АЛЬБОМ — витрина лучших фото клуба.
# Источники: открытые альбомы сообщества ВК «Хаски»
# (vk.ru/albums-227779289, 435+ фото). Файлы — static/assets/album.
# ============================================================
ALBUM_CATS = [
    ("volleyball", "Волейбол"),
    ("football",   "Мини-футбол"),
    ("tennis",     "Настольный теннис"),
    ("fidgetal",   "Фиджитал"),
    ("darts",      "Дартс"),
    ("cross",      "Кросс"),
]

@bp.route("/album/")
def album():
    cat_names = dict(ALBUM_CATS)
    all_photos = [
        dict(photo, cat_name=cat_names[photo["cat"]], image_url=image_url("album", photo["file"]))
        for photo in _q("SELECT * FROM album WHERE cat = ANY(%s) ORDER BY sort, id", list(cat_names))
    ]
    featured = next((photo for photo in all_photos if photo["featured"]), None)
    return render_template(
        "album.html",
        cats=ALBUM_CATS,
        photos=[photo for photo in all_photos if not photo["featured"]],
        featured=featured,
        total=len(all_photos),
    )
