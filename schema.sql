-- ============================================================
-- ССК «ХАСКИ» — СХЕМА БАЗЫ ДАННЫХ (SQLite)
-- Правило конкурса §3.3: жюри должно иметь полный доступ к БД.
-- Всё первичное (сид) — проверенные факты из сообщества ВК.
-- Плейсхолдеры → "[уточняется]" до данных от клуба.
-- ============================================================

PRAGMA foreign_keys = ON;

-- ---------- Дисциплины клуба (6 шт., сид) ----------
DROP TABLE IF EXISTS disciplines;
CREATE TABLE disciplines (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  slug          TEXT NOT NULL UNIQUE,     -- football / basket3x3 ...
  name          TEXT NOT NULL,
  icon          TEXT NOT NULL DEFAULT 'medal', -- ключ SVG-иконки
  badge         TEXT,
  description   TEXT NOT NULL,
  schedule_note TEXT DEFAULT 'расписание уточняется',
  sort          INTEGER NOT NULL DEFAULT 0
);

-- ---------- Еженедельное расписание тренировок ----------
DROP TABLE IF EXISTS trainings;
CREATE TABLE trainings (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  day_of_week TEXT NOT NULL,              -- «Понедельник» .. «Воскресенье»
  time_slot   TEXT NOT NULL,              -- «18:30 – 20:00»
  discipline  TEXT NOT NULL,              -- «Мини-футбол»
  place       TEXT NOT NULL,              -- «Спортзал ЮУТУ, зал 201»
  coach       TEXT DEFAULT '',            -- тренер / группа
  note        TEXT DEFAULT '',            -- пометка («основная группа», «уточняется»)
  sort        INTEGER NOT NULL DEFAULT 0
);

-- ---------- События календаря ----------
DROP TABLE IF EXISTS events;
CREATE TABLE events (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  title      TEXT NOT NULL,
  discipline TEXT NOT NULL,               -- человекочитаемое: «мини-футбол»
  event_date TEXT,                        -- NULL → «дата уточняется»
  place      TEXT,
  status     TEXT NOT NULL DEFAULT 'soon' CHECK (status IN ('done','soon','tbd')),
  result     TEXT,                         -- «4 место командой» и т.п.
  sort       INTEGER NOT NULL DEFAULT 0
);

-- ---------- Результаты (медали спартакиады и турниров) ----------
DROP TABLE IF EXISTS results;
CREATE TABLE results (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  competition  TEXT NOT NULL,
  place        INTEGER NOT NULL,
  group_name   TEXT NOT NULL,             -- «М-103»
  points       TEXT DEFAULT '[уточняется]',
  note         TEXT,
  updated_at   TEXT NOT NULL DEFAULT ''
);

-- ---------- Достижения в цифрах (счётчики главной) ----------
DROP TABLE IF EXISTS stats;
CREATE TABLE stats (
  key    TEXT PRIMARY KEY,
  value  INTEGER NOT NULL,
  label  TEXT NOT NULL,
  suffix TEXT DEFAULT ''
);

-- ---------- Новости клуба ----------
DROP TABLE IF EXISTS news;
CREATE TABLE news (
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  date     TEXT NOT NULL,
  category TEXT NOT NULL,
  title    TEXT NOT NULL,
  body     TEXT NOT NULL,
  image    TEXT DEFAULT 'Баннер_обложка_ВК.jpg',
  post_url TEXT NOT NULL DEFAULT 'https://vk.ru/ssc_husky_official',
  sort     INTEGER NOT NULL DEFAULT 0
);

-- ---------- Руководство клуба ----------
DROP TABLE IF EXISTS leaders;
CREATE TABLE leaders (
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  slug     TEXT NOT NULL UNIQUE,
  name     TEXT NOT NULL,
  role     TEXT NOT NULL,
  initials TEXT NOT NULL,
  photo    TEXT DEFAULT '',               -- имя файла в static/assets/leaders/ или URL
  sort     INTEGER NOT NULL DEFAULT 0
);

-- ---------- Партнёры клуба ----------
DROP TABLE IF EXISTS partners;
CREATE TABLE partners (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  slug        TEXT NOT NULL UNIQUE,
  name        TEXT NOT NULL,
  category    TEXT NOT NULL,
  icon        TEXT NOT NULL DEFAULT 'shield',
  description TEXT NOT NULL,
  url         TEXT DEFAULT '',
  sort        INTEGER NOT NULL DEFAULT 0
);

-- ---------- Заявки на пробное занятие (форма записи → БД) ----------
DROP TABLE IF EXISTS applications;
CREATE TABLE applications (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  name       TEXT NOT NULL,
  group_name TEXT NOT NULL,
  discipline TEXT NOT NULL,
  contact    TEXT NOT NULL,
  status     TEXT NOT NULL DEFAULT 'Новая'
);

-- ---------- Обратная связь (страница контактов) ----------
DROP TABLE IF EXISTS messages;
CREATE TABLE messages (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  name       TEXT NOT NULL,
  contact    TEXT NOT NULL,
  body       TEXT NOT NULL
);

-- ---------- Администраторы и редакторы расписания ----------
DROP TABLE IF EXISTS admins;
CREATE TABLE admins (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  username      TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  role          TEXT NOT NULL DEFAULT 'editor' CHECK (role IN ('admin','editor')),
  display_name  TEXT NOT NULL DEFAULT ''
);

-- ============================================================
-- ПЕРВИЧНЫЕ ДАННЫЕ (сид), факты из сообщества ВК
-- ============================================================

INSERT INTO disciplines (slug, name, icon, badge, description, schedule_note, sort) VALUES
  ('football',   'Мини-футбол',      'football',   'Спартакиада вуза',      'Зачёт между группами. Сентябрьский тур: золото у М-103.', 'Вт 18:30, зал 201 — уточняется', 1),
  ('basket3x3',  'Баскетбол 3×3',    'basketball', '1 место УниверЛиги',    'Победители областной Универсиады 2026, лучший игрок — Коржов Евгений.', 'Чт 20:00, спортзал — уточняется', 2),
  ('volleyball', 'Волейбол',         'volleyball', 'Финалист сезона 24/25', 'Спартакиада вуза: две ветки — основная и финальная.', 'Пн 19:00, зал 102 — уточняется', 3),
  ('fidgetal',   'Фиджитал-спорт',   'gamepad',    'Турнир «Баскетбол»',    'Спорт и цифровые технологии — начинаем новые дисциплины.', 'Пт 17:30, формат уточняется', 4),
  ('darts',      'Дартс',            'target',     'Чемпионат 24/25',       'Точный на прицеле? Клуб держит чемпионат каждый сезон.', 'Ср 18:00, по расписанию', 5),
  ('cross',      'Кросс',            'runner',     'УниверЛига',            'Команда из 12 человек — 4 место в командном зачёте кросса Универсиады.', 'Сб 10:00, стадион — уточняется', 6);

INSERT INTO trainings (day_of_week, time_slot, discipline, place, coach, note, sort) VALUES
  ('Понедельник', '19:00 – 20:30', 'Волейбол',       'Спортзал ЮУТУ, зал 102',        'Сборная и общая секция', 'время уточняется', 1),
  ('Вторник',     '18:30 – 20:00', 'Мини-футбол',    'Площадка ЮУТУ, зал 201',        'Общая секция',           'время уточняется', 2),
  ('Среда',       '18:00 – 19:30', 'Дартс',          'Комсомольский пр., 113а',       'Открытая секция',        'по расписанию клуба', 3),
  ('Четверг',     '20:00 – 21:30', 'Баскетбол 3×3',  'Спортзал ЮУТУ',                 'Сборная ЮУТУ',           'время уточняется', 4),
  ('Пятница',     '17:30 – 19:00', 'Фиджитал-спорт', 'Киберкласс и спортзал ЮУТУ',    'Игровые составы',        'формат уточняется', 5),
  ('Суббота',     '10:00 – 11:30', 'Кросс',          'Городской стадион / лыжная база','Команда УниверЛиги',    'по погоде, уточняется', 6);

INSERT INTO events (title, discipline, event_date, place, status, result, sort) VALUES
  ('Кросс Универсиады',                      'кросс',      '29.09.2026', 'городская лыжная база, Челябинск', 'done', '4 место командой (12 человек)', 1),
  ('Спартакиада · мини-футбол',              'мини-футбол','30.09.2026', 'площадка ЮУТУ, Комсомольский пр., 113а', 'done', '1 место — М-103, 2 — З-113, 3 — ТД-206', 2),
  ('Универсиада · волейбол',                 'волейбол',   NULL,         NULL, 'tbd', NULL, 3),
  ('Спартакиада · мини-футбол, ранние туры', 'мини-футбол',NULL,         '[уточнить из расписания]', 'soon', NULL, 4);

INSERT INTO results (competition, place, group_name, points, note, updated_at) VALUES
  ('Спартакиада · мини-футбол, внутренний зачёт', 1, 'М-103',  '[уточняется]', 'сентябрьский тур', '30.09.2026'),
  ('Спартакиада · мини-футбол, внутренний зачёт', 2, 'З-113',  '[уточняется]', 'сентябрьский тур', '30.09.2026'),
  ('Спартакиада · мини-футбол, внутренний зачёт', 3, 'ТД-206', '[уточняется]', 'сентябрьский тур', '30.09.2026');

INSERT INTO stats (key, value, label, suffix) VALUES
  ('founded',     2012, 'год основания клуба', ''),
  ('disciplines',    6, 'спортивных дисциплин', ''),
  ('photos',       430, 'фото в архиве клуба', '+'),
  ('cross_team',    12, 'человек — команда кросса', '');

INSERT INTO news (date, category, title, body, image, post_url, sort) VALUES
  ('01.10.2026', 'спорт клуба', 'Студенческий спорт Южного Урала: итоги и новые цели', 'Совещание РССС в УралГУФК: клуб «Хаски» — о перспективах регионального студенческого спорта.', 'news/news_138.jpg', 'https://vk.ru/wall-227779289_138', 1),
  ('02.10.2026', 'мини-футбол', 'Спартакиада: золото у М-103',   '30 сентября на площадке ЮУТУ прошли соревнования внутренней спартакиады по мини-футболу.', 'news/news_136.jpg', 'https://vk.ru/wall-227779289_136', 2),
  ('28.09.2026', 'баскетбол',   'ЮУТУ — победители турнира 3×3 Универсиады', 'Наши юноши первые; лучший игрок турнира — Коржов Евгений.', 'news/news_131.jpg', 'https://vk.ru/wall-227779289_131', 3);

INSERT INTO leaders (slug, name, role, initials, photo, sort) VALUES
  ('vasiliev',    'Сергей Александрович Васильев',   'Руководитель студенческого спортивного клуба «Хаски»', 'СВ', '', 1),
  ('komissarova', 'Снежана Андреевна Комиссарова',   'Специалист отдела по воспитательной работе и молодёжной политике ЮУТУ', 'СК', '', 2);

INSERT INTO partners (slug, name, category, icon, description, url, sort) VALUES
  ('inueco',     'Южно-Уральский технологический университет', 'Базовый вуз клуба',     'university', 'Родной университет ССК «Хаски»: спортивная инфраструктура, поддержка сборных команд и проведение внутренней спартакиады с 2012 года.', 'https://www.inueco.ru/', 1),
  ('rsss',       'Российский студенческий спортивный союз',    'Федеральный партнёр',   'globe',      'Всероссийская организация студенческого спорта: региональные совещания, календари Универсиад и развитие клубного движения Южного Урала.', 'https://studsport.ru/', 2),
  ('assk',       'АССК России',                                'Ассоциация клубов',     'trophy',     'Ассоциация студенческих спортивных клубов России: образовательные проекты, всероссийские фестивали и номинация «Спортивное сообщество года».', 'https://asskr.ru/', 3),
  ('univerliga', 'Проект «УниверЛига Регионов»',               'Региональная лига',     'medal',      'Соревновательная площадка студенческих сборных региона по баскетболу 3×3, лёгкоатлетическому кроссу, волейболу и командным видам спорта.', 'https://vk.ru/ssc_husky_official', 4),
  ('urk',        'Уральский региональный колледж',             'Образовательный партнёр','handshake', 'Партнёр по совместным турнирам, товарищеским матчам и развитию молодёжной спортивной среды в Челябинске.', 'https://urk74.ru/', 5),
  ('tankograd',  'АСБ «Танкоград»',                            'Медиа и трансляции',    'video',      'Освещение студенческих баскетбольных турниров Челябинска, прямые эфиры матчей и медиаподдержка игр сборной клуба.', 'https://vk.ru/asb.tankograd', 6);
