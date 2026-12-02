# ============================================================
# Публичные страницы ССК «Хаски»
# Главная — «Пролёт карточек» (3D-карточки летят снизу вверх,
# клик по карточке ведёт в соответствующий раздел сайта).
# ============================================================
import os
from urllib.parse import quote
from flask import Blueprint, current_app, render_template, session, url_for

from db import get_db

bp = Blueprint("pages", __name__)


def _q(sql, *args):
    return get_db().execute(sql, args).fetchall()


def _resolve_leader_photo(row):
    """Возвращает готовый URL фотографии руководителя (из БД или папки static/assets/leaders)."""
    photo = (row["photo"] or "").strip()
    if photo:
        if photo.startswith(("http://", "https://", "/")):
            return photo
        return url_for("static", filename=f"assets/leaders/{photo}")

    slug = row["slug"]
    leaders_dir = os.path.join(current_app.root_path, "static", "assets", "leaders")
    for ext in (".jpg", ".jpeg", ".png", ".webp"):
        fname = f"{slug}{ext}"
        if os.path.isfile(os.path.join(leaders_dir, fname)):
            return url_for("static", filename=f"assets/leaders/{fname}")
    return ""


@bp.route("/")
def index():
    disciplines = _q("SELECT * FROM disciplines ORDER BY sort")
    events = _q(
        "SELECT * FROM events"
        " WHERE status IN ('done','soon','tbd') ORDER BY sort LIMIT 4"
    )
    medals = _q(
        "SELECT * FROM results ORDER BY updated_at DESC, place ASC LIMIT 3"
    )
    news = _q("SELECT * FROM news ORDER BY sort LIMIT 3")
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
    medals = _q("SELECT * FROM results ORDER BY updated_at DESC, place ASC LIMIT 3")
    leader_rows = _q("SELECT * FROM leaders ORDER BY sort, id")
    leaders = []
    for r in leader_rows:
        item = dict(r)
        item["photo_url"] = _resolve_leader_photo(r)
        leaders.append(item)
    return render_template("about.html", medals=medals, leaders=leaders)


@bp.route("/partners/")
def partners():
    partners_list = _q("SELECT * FROM partners ORDER BY sort, id")
    return render_template("partners.html", partners=partners_list)


@bp.route("/sport/")
def sport():
    disciplines = _q("SELECT * FROM disciplines ORDER BY sort")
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
    medals = _q("SELECT * FROM results ORDER BY updated_at DESC, place ASC")
    stats = _q("SELECT * FROM stats ORDER BY key")
    return render_template("results.html", medals=medals, stats=stats)


@bp.route("/news/")
def news():
    news_list = _q("SELECT * FROM news ORDER BY sort")
    return render_template("news.html", news_list=news_list)


# ============================================================
# АЛЬБОМ — витрина лучших фото клуба (26 кадров).
# Источники: открытые альбомы сообщества ВК «Хаски»
# (vk.ru/albums-227779289, 435+ фото). Файлы — static/assets/album.
# ============================================================
ALBUM_CATS = [
    ("team",       "Команда и имидж"),
    ("volleyball", "Волейбол"),
    ("football",   "Мини-футбол"),
    ("tennis",     "Настольный теннис"),
    ("fidgetal",   "Фиджитал"),
    ("darts",      "Дартс"),
    ("cross",      "Кросс"),
]

ALBUM_PHOTOS = [
    {"file": "imidj_457239054.jpg", "cat": "team", "featured": True, "w": 1200, "h": 800,
     "title": "Сборная клуба в клубной форме",
     "alt": "Групповой портрет команды ССК «Хаски» в клубной форме на белом студийном фоне"},
    {"file": "imidj_457239021.jpg", "cat": "team", "w": 1200, "h": 800,
     "title": "Настроение клуба",
     "alt": "Студия: четыре студента смеются в обнимку на фоне зелёного мха"},
    {"file": "imidj_457239024.jpg", "cat": "team", "w": 1200, "h": 800,
     "title": "Спорт — часть жизни",
     "alt": "Портрет студента с футбольным мячом на ладони в студии"},
    {"file": "imidj_457239034.jpg", "cat": "team", "w": 1200, "h": 800,
     "title": "Куча-мала в студии",
     "alt": "Весёлая группа студентов обнимается, один показывает жест «ок»"},
    {"file": "foot_457239646.jpg", "cat": "football", "w": 1200, "h": 800,
     "title": "Спартакиада вуза: общий кадр",
     "alt": "Сводные команды спартакиады ЮУТУ на футбольном поле с мячом"},
    {"file": "foot_457239675.jpg", "cat": "football", "w": 1200, "h": 800,
     "title": "Судья в фирменной форме",
     "alt": "Арбитр в голубой накидке «Хаски» на фоне играющих команд"},
    {"file": "foot_457239639.jpg", "cat": "football", "w": 1200, "h": 800,
     "title": "Инструктаж перед туром",
     "alt": "Тренер объясняет план игры команде в жёлтых манишках"},
    {"file": "foot_457239684.jpg", "cat": "football", "w": 1200, "h": 800,
     "title": "Вратарь вводит мяч в игру",
     "alt": "Вратарь в розовой форме готовится передать мяч на поле"},
    {"file": "vol_457239402.jpg", "cat": "volleyball", "w": 1200, "h": 801,
     "title": "Награждение финалистов",
     "alt": "Вручение диплома и сувенира волейболистам на краю площадки"},
    {"file": "vol_457239441.jpg", "cat": "volleyball", "w": 1200, "h": 801,
     "title": "Медалисты с тренером",
     "alt": "Медалисты волейбольного финала стоят рядом с наставником"},
    {"file": "vol_457239442.jpg", "cat": "volleyball", "w": 1200, "h": 801,
     "title": "Команда-финалист у сетки",
     "alt": "Девушки в чёрной форме с медалями обнимаются у волейбольной сетки"},
    {"file": "vol_457239404.jpg", "cat": "volleyball", "w": 1200, "h": 801,
     "title": "Тренировочный тур в зале",
     "alt": "Игроки в зелёных манишках разминаются на тренировке волейболом в зале"},
    {"file": "tennis_457239141.jpg", "cat": "tennis", "w": 1200, "h": 800,
     "title": "Чемпионат клуба по настольному теннису",
     "alt": "Игрок у теннисного стола, за партой наблюдающие зрители"},
    {"file": "tennis_457239151.jpg", "cat": "tennis", "w": 1200, "h": 800,
     "title": "Удар форхендом",
     "alt": "Игрок исполняет удар форхендом красной ракеткой над столом"},
    {"file": "tennis_457239162.jpg", "cat": "tennis", "w": 1200, "h": 800,
     "title": "Эмоции победы",
     "alt": "Игрок в красной футболке обнимает товарища после выигрыша партии"},
    {"file": "tennis_457239176.jpg", "cat": "tennis", "w": 1200, "h": 800,
     "title": "Трибуны фанатеют",
     "alt": "Болельщик аплодирует после яркого розыгрыша"},
    {"file": "fidget_457239196.jpg", "cat": "fidgetal", "w": 1200, "h": 801,
     "title": "Поддержка на турнире",
     "alt": "Студенческая группа поддержки с синими помпонами у трибун зала"},
    {"file": "fidget_457239229.jpg", "cat": "fidgetal", "w": 1200, "h": 801,
     "title": "Награды турнира «Баскетбол»",
     "alt": "Кубки и баскетбольный мяч на полу игрового зала"},
    {"file": "fidget_457239231.jpg", "cat": "fidgetal", "w": 1200, "h": 898,
     "title": "Данк в игровой зал",
     "alt": "Игрок в чёрной форме выполняет данк в прыжке к кольцу"},
    {"file": "fidget_457239233.jpg", "cat": "fidgetal", "w": 1200, "h": 839,
     "title": "Победители фиджитал-турнира",
     "alt": "Два игрока с медалями и грамотой фиджитал-турнира"},
    {"file": "darts_457239101.jpg", "cat": "darts", "w": 1200, "h": 900,
     "title": "Момент броска",
     "alt": "Девушка выпускает дротик по мишени в спортзале"},
    {"file": "darts_457239115.jpg", "cat": "darts", "w": 1200, "h": 679,
     "title": "Командный зачёт дартс",
     "alt": "Команда дартсменов с дипломами на фоне мишени"},
    {"file": "darts_457239122.jpg", "cat": "darts", "w": 1200, "h": 903,
     "title": "Призёры чемпионата по дартс",
     "alt": "Группа победителей чемпионата по дартс с дипломами"},
    {"file": "cross_457239792.jpg", "cat": "cross", "w": 915, "h": 1200,
     "title": "Кросс Универсиады: темп",
     "alt": "Бегун с номером 178 бежит по лесной дистанции"},
    {"file": "cross_457239795.jpg", "cat": "cross", "w": 1200, "h": 900,
     "title": "Сборная клуба на кроссе",
     "alt": "Команда «Хаски» с флагами Универсиады и баннером клуба"},
    {"file": "cross_457239800.jpg", "cat": "cross", "w": 1200, "h": 800,
     "title": "Перед стартом",
     "alt": "Шеренга бегунов в номерах ждёт стартовый выстрел"},
]


@bp.route("/album/")
def album():
    cat_names = dict(ALBUM_CATS)
    enriched = [{**p, "cat_name": cat_names[p["cat"]]} for p in ALBUM_PHOTOS]
    featured = next((p for p in enriched if p.get("featured")), None)
    photos = [p for p in enriched if not p.get("featured")]
    return render_template(
        "album.html",
        cats=ALBUM_CATS,
        photos=photos,
        featured=featured,
        total=len(enriched),
    )
